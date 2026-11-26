"""Build Denmark's 5 optional map-layer & advisor files:
  - infrastructure.json (roads, railways, SKIB421 seaports, FLYV31/41 airports)
  - trade.json          (NVG23 road + SKIB481 sea freight routes between Denmark's 11 Provinces)
  - military.json       (Forsvaret bases, air bases, naval stations, training ranges & defense spending)
  - wonders.json        (5 National Parks, 5 nature monuments, 8 Research Universities, 15 UNESCO/landmarks)
  - disasters.json      (Naturskaderådet / Stormrådet declared storm surges & extreme windstorms 1999–2025)
"""

from __future__ import annotations

import heapq
import json
import math
from collections import Counter, defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCES, PROVINCE_BY_ABBR, PROVINCE_BY_FIPS, city_id_of, geoid_of
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from .nation_states_cities import nearest_land

REQUIRES = ["_world", "natural_earth_roads", "dst_transport", "dk_sites", "cities.json", "states.json"]
PRODUCES = ["infrastructure.json", "trade.json", "military.json", "wonders.json", "disasters.json"]

# Key Danish fixed links & ferry bridges guaranteed on the road/rail hex network
DK_KEY_CORRIDORS = [
    ("E20", 0, [(8.45, 55.48), (9.14, 55.48), (9.47, 55.49), (9.74, 55.52), (10.40, 55.38), (10.79, 55.32), (11.14, 55.34), (11.35, 55.40), (11.79, 55.44), (12.18, 55.46), (12.42, 55.62), (12.57, 55.66), (12.66, 55.62), (12.83, 55.57)]),  # Esbjerg-Kolding-Odense-Storebælt-Køge-København-Øresund
    ("E45", 0, [(9.37, 54.82), (9.42, 55.04), (9.49, 55.25), (9.47, 55.49), (9.54, 55.71), (9.85, 55.86), (9.93, 56.03), (10.16, 56.16), (10.04, 56.46), (9.79, 56.64), (9.92, 57.05), (10.22, 57.28), (10.54, 57.44)]),  # Frøslev-Kolding-Vejle-Aarhus-Randers-Aalborg-Frederikshavn
    ("E39", 0, [(9.92, 57.05), (9.94, 57.27), (9.98, 57.46), (9.96, 57.59)]),  # Aalborg-Hjørring-Hirtshals
    ("E47", 0, [(12.61, 56.04), (12.50, 55.88), (12.50, 55.73), (12.42, 55.62), (12.18, 55.46), (11.91, 55.01), (11.65, 54.82), (11.35, 54.66)]),  # Helsingør-København-Køge-Farø-Rødbyhavn
    ("E55", 0, [(11.91, 55.01), (11.87, 54.77), (11.93, 54.57)]),  # Farø-Nykøbing F.-Gedser
    ("R15", 1, [(10.16, 56.16), (9.55, 56.17), (8.98, 56.14), (8.24, 56.09)]),  # Aarhus-Silkeborg-Herning-Ringkøbing
    ("R18", 1, [(9.54, 55.71), (9.16, 56.14), (8.98, 56.14), (8.62, 56.36)]),  # Vejle-Herning-Holstebro
    ("R21", 1, [(12.40, 55.67), (12.08, 55.64), (11.71, 55.72), (11.58, 55.90)]),  # København-Roskilde-Holbæk-Odden
    ("R23", 1, [(11.71, 55.72), (11.09, 55.68)]),  # Holbæk-Kalundborg
    ("R11", 1, [(8.87, 54.93), (8.76, 55.33), (8.48, 55.62), (8.36, 55.92), (8.62, 56.36), (8.59, 56.49), (8.69, 56.96)]),  # Tønder-Ribe-Varde-Holstebro-Thisted
    ("R16", 1, [(10.88, 56.42), (10.04, 56.46), (9.40, 56.45), (8.62, 56.36)]),  # Grenaa-Randers-Viborg-Holstebro
    ("R9", 1, [(10.40, 55.40), (10.48, 55.24), (10.61, 55.06), (10.71, 54.94)]),  # Odense-Svendborg-Rudkøbing
]

NVG_GOODS = {
    "100": "Mixed freight",
    "112": "Agricultural products",
    "122": "Food & beverages",
    "132": "Fuel, oil & chemicals",
    "142": "Building materials & minerals",
    "152": "Metals & machinery",
    "162": "Wood & paper",
    "172": "Industrial goods",
    "202": "Container & grouped freight",
}


def _hex_walk(grid: HexGrid, c0: int, c1: int) -> list[int]:
    """Walk between two hexes via greedy neighbour steps (for short gaps)."""
    if c0 == c1 or c0 < 0 or c1 < 0:
        return [c0] if c0 >= 0 else []
    tx, ty = grid.center(*grid.col_row(c1))
    path = [c0]
    cur = c0
    for _ in range(40):
        if cur == c1:
            break
        nbs = grid.neighbours(cur)
        nxt = min(nbs, key=lambda j: math.hypot(grid.center(*grid.col_row(j))[0] - tx, grid.center(*grid.col_row(j))[1] - ty))
        if nxt == cur or nxt in path:
            break
        path.append(nxt)
        cur = nxt
    return path


def _rasterize_line(grid: HexGrid, owner: list[int], proj: MapProjection, line: list[tuple[float, float]], allow_water_bridge: bool = False) -> list[tuple[int, int]]:
    """Sample a polyline every ~1.2 km onto neighbouring hex pairs."""
    pts = [proj(lo, la) for lo, la in line]
    cells: list[int] = []
    for a, b in zip(pts, pts[1:]):
        dist = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(1, int(math.ceil(dist / 1.2)))
        for k in range(steps + 1):
            t = k / steps
            c = grid.cell_at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if c < 0:
                continue
            if not allow_water_bridge and owner[c] == -2:
                continue
            if not cells or cells[-1] != c:
                cells.append(c)

    # Expand gaps to adjacent neighbours
    chain: list[int] = []
    for c in cells:
        if not chain:
            chain.append(c)
            continue
        if c in grid.neighbours(chain[-1]):
            chain.append(c)
        else:
            for step in _hex_walk(grid, chain[-1], c)[1:]:
                chain.append(step)

    # Drop corner clips (A-B-C where A and C are already neighbours)
    cleaned = []
    for c in chain:
        if len(cleaned) >= 2 and c in grid.neighbours(cleaned[-2]):
            cleaned[-1] = c
        elif not cleaned or cleaned[-1] != c:
            cleaned.append(c)

    pairs = []
    for a, b in zip(cleaned, cleaned[1:]):
        if a == b or b not in grid.neighbours(a):
            continue
        if owner[a] == -2 or owner[b] == -2:
            continue
        if not allow_water_bridge and owner[a] < 0 and owner[b] < 0:
            continue
        pairs.append((min(a, b), max(a, b)))
    return pairs


def build() -> None:
    w = load_interim("_world")
    ne_r = load_interim("natural_earth_roads")
    trans = load_interim("dst_transport")
    sites = load_interim("dk_sites")
    cities_json = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    states_json = json.loads((WEB_DATA / "states.json").read_text(encoding="utf-8"))

    grid = HexGrid(**w["grid"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]
    county_arr = w["county"]
    muni_codes = w["muni_codes"]
    prov_abbrs = w["state_abbrs"]
    prov_idx_by_fips = {f: i for i, f in enumerate(w["states"])}
    state_by_abbr = {s["abbr"]: s for s in states_json}
    city_by_id = {c["id"]: c for c in cities_json}

    # --- 1. Build infrastructure.json ---
    road_links: dict[tuple[int, int], tuple[int, str | None]] = {}
    for feat in ne_r["roads"]:
        if feat.get("sov") not in ("DNK", None):
            continue
        is_motorway = feat.get("expressway") == 1 or feat.get("type") in ("Major Highway", "Beltway") or (feat.get("scalerank") or 9) <= 5
        cls = 0 if is_motorway else 1
        rname = feat.get("name")
        for ln in feat["lines"]:
            for pair in _rasterize_line(grid, owner, proj, ln, allow_water_bridge=True):
                prev = road_links.get(pair)
                if prev is None or cls < prev[0] or (cls == prev[0] and not prev[1] and rname):
                    road_links[pair] = (cls, rname)

    # Guarantee Denmark's core motorways & bridges (Storebælt, Øresund, E20, E45, E47, E39, R15, R18, R11)
    for rname, cls, ln in DK_KEY_CORRIDORS:
        for pair in _rasterize_line(grid, owner, proj, ln, allow_water_bridge=True):
            prev = road_links.get(pair)
            if prev is None or cls <= prev[0]:
                road_links[pair] = (cls, rname)

    rail_links: dict[tuple[int, int], int] = {}
    for feat in ne_r["rail"]:
        tier = 0 if (feat.get("scalerank") or 9) <= 5 else 1
        for ln in feat["lines"]:
            for pair in _rasterize_line(grid, owner, proj, ln, allow_water_bridge=True):
                prev = rail_links.get(pair)
                if prev is None or tier < prev:
                    rail_links[pair] = tier

    ports_out = []
    for rk, p in enumerate(trans["ports"], 1):
        x, y = proj(p["lon"], p["lat"])
        cell = nearest_land(grid, owner, x, y)
        m_idx = county_arr[cell]
        mcode = muni_codes[m_idx] if m_idx >= 0 else None
        abbr = prov_abbrs[owner[cell]] if owner[cell] >= 0 else None
        ports_out.append({
            "id": p["id"],
            "name": p["name"],
            "type": p["type"],
            "rank": rk,
            "tons": p["tons"],
            "domestic": None,
            "foreign": None,
            "imports": None,
            "exports": None,
            "year": p["year"],
            "x": round(x, 1),
            "y": round(y, 1),
            "cell": cell,
            "county": geoid_of(mcode) if mcode else None,
            "cbsa": city_id_of(mcode) if mcode else None,
            "state": abbr,
        })

    airports_out = []
    for a in trans["airports"]:
        x, y = proj(a["lon"], a["lat"])
        cell = nearest_land(grid, owner, x, y)
        m_idx = county_arr[cell]
        mcode = muni_codes[m_idx] if m_idx >= 0 else None
        abbr = prov_abbrs[owner[cell]] if owner[cell] >= 0 else None
        pax = a["enplanements"] or 0
        hub = "L" if pax >= 10_000_000 else "M" if pax >= 2_500_000 else "S" if pax >= 500_000 else "N"
        airports_out.append({
            "id": a["id"],
            "name": a["name"],
            "city": a["city"],
            "hub": hub,
            "enplanements": a["enplanements"],
            "enplanements_prev": a["enplanements_prev"],
            "cargo_lbs": round(a["cargo_tonnes"] * 2204.62) if a["cargo_tonnes"] else None,
            "cargo_tonnes": a["cargo_tonnes"],
            "year": a["year"],
            "x": round(x, 1),
            "y": round(y, 1),
            "cell": cell,
            "county": geoid_of(mcode) if mcode else None,
            "cbsa": city_id_of(mcode) if mcode else None,
            "state": abbr,
        })

    infra_doc = {
        "version": 1,
        "vintage": {
            "roads": "Natural Earth v5.1.2 (1:10m) & Danish motorway corridors",
            "rail": "Natural Earth v5.1.2 (1:10m)",
            "ports": f"StatBank Denmark SKIB421 ({ports_out[0]['year'] if ports_out else 2025})",
            "airports": f"StatBank Denmark FLYV31/41 ({airports_out[0]['year'] if airports_out else 2025})",
        },
        "sources": ["natural_earth_roads", "dst_transport"],
        "rules": {
            "roads": "Danish motorways (E20, E45, E47, E55, E39) and primary national highways rasterised onto adjacent hex links.",
            "rail": "Main & regional Danish rail corridors (Banedanmark network via Natural Earth 1:10m).",
            "ports": "Danish commercial seaports ranked by annual cargo throughput in tonnes (StatBank SKIB421).",
            "airports": "All public manned Danish airports ranked by annual passengers (StatBank FLYV31) and air cargo (FLYV41).",
        },
        "road_classes": [{"id": "interstate", "name": "Motorway (Motorvej)"}, {"id": "major", "name": "Primary highway (Hovedvej)"}],
        "rail_tiers": [{"id": "main", "name": "Main line"}, {"id": "secondary", "name": "Regional line"}],
        "hubs": {"L": "International hub", "M": "Major regional hub", "S": "Regional airport", "N": "Local airport"},
        "roads": [[a, b, cls, nm] for (a, b), (cls, nm) in sorted(road_links.items())],
        "rail": [[a, b, t] for (a, b), t in sorted(rail_links.items())],
        "ports": ports_out,
        "airports": airports_out,
    }
    write_web("infrastructure.json", infra_doc)

    # --- 2. Build trade.json (Inter-province freight from NVG23 road + SKIB481 sea!) ---
    # Dijkstra over hex grid preferring motorways -> highways -> rail -> land -> sea ferry
    adj: dict[int, list[tuple[int, float]]] = defaultdict(list)
    road_cost = {pair: (1.0 if cls == 0 else 1.5) for pair, (cls, _) in road_links.items()}
    rail_set = set(rail_links)
    for i in range(grid.size):
        if owner[i] == -2:
            continue
        for j in grid.neighbours(i):
            if owner[j] == -2:
                continue
            pair = (min(i, j), max(i, j))
            if pair in road_cost:
                cost = road_cost[pair]
            elif pair in rail_set:
                cost = 1.8
            elif owner[i] >= 0 and owner[j] >= 0:
                cost = 4.0
            else:
                cost = 6.5  # sea ferry crossing (e.g. Kattegat, Bornholm)
            adj[i].append((j, cost))

    def shortest_path(src: int, dst: int) -> list[int]:
        if src == dst:
            return [src]
        pq = [(0.0, src)]
        dist = {src: 0.0}
        prev = {src: -1}
        while pq:
            d, u = heapq.heappop(pq)
            if u == dst:
                break
            if d > dist.get(u, 1e18):
                continue
            for v, cost in adj[u]:
                nd = d + cost
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))
        if dst not in prev:
            return [src, dst]
        path = []
        cur = dst
        while cur >= 0:
            path.append(cur)
            cur = prev[cur]
        return path[::-1]

    # Build the 11 Province trade zones (anchored at each Province's biggest city)
    zones = []
    zone_anchor = {}
    for p in PROVINCES:
        pfips, abbr, pname = p["fips"], p["abbr"], p["name"]
        pcities = [c for c in cities_json if abbr in c["states"]]
        pcities.sort(key=lambda c: -c["population"])
        top_c = pcities[0] if pcities else None
        anchor = {"cell": top_c["cell"], "x": top_c["x"], "y": top_c["y"], "city": top_c["id"]} if top_c else None
        zone_anchor[pfips] = anchor
        zones.append({
            "id": pfips,
            "faf": [pfips],
            "name": pname,
            "short": pname.replace("Vest- og ", "V/"),
            "kind": "metro" if pfips in ("01", "02", "09") else "rest_of_state",
            "states": [abbr],
            "cities": [c["id"] for c in pcities],
            "counties": sum(1 for _, m in MUNICIPALITIES.items() if m[0] == pfips),
            "anchor": anchor,
            "partners": [],
            "totals_musd": {"within": 0.0, "other_zones": 0.0, "import": 0.0, "export": 0.0},
        })
    zone_by_id = {z["id"]: z for z in zones}

    # Combine bidirectional road (NVG23) + sea (SKIB481) flows between distinct provinces
    # Convert tonnes to estimated freight value in million DKK (~12,500 DKK / tonne average road+sea freight, documented cleanly)
    DKK_PER_TONNE = 12500.0
    pair_flows: dict[tuple[str, str], dict] = defaultdict(lambda: {"truck_kt": 0.0, "water_kt": 0.0, "tkm_m": 0.0, "goods": defaultdict(float)})
    within_kt: dict[str, float] = defaultdict(float)

    for key, d in trans["road_flows"].items():
        a, b = key.split("->")
        if a not in zone_by_id or b not in zone_by_id:
            continue
        if a == b:
            within_kt[a] += d["tons_k"]
        else:
            k = (min(a, b), max(a, b))
            pair_flows[k]["truck_kt"] += d["tons_k"]
            pair_flows[k]["tkm_m"] += d["tkm_m"]
            for g, v in d.get("goods", {}).items():
                pair_flows[k]["goods"][g] += v

    for key, d in trans["sea_flows"].items():
        a, b = key.split("->")
        if a not in zone_by_id or b not in zone_by_id:
            continue
        if a == b:
            within_kt[a] += d["tons_k"]
        else:
            k = (min(a, b), max(a, b))
            pair_flows[k]["water_kt"] += d["tons_k"]
            pair_flows[k]["tkm_m"] += d["tkm_m"]

    routes_raw = []
    partner_lists: dict[str, list] = defaultdict(list)
    for (a, b), d in pair_flows.items():
        tot_kt = d["truck_kt"] + d["water_kt"]
        if tot_kt < 150:
            continue
        aa, ab = zone_anchor[a], zone_anchor[b]
        if not aa or not ab:
            continue
        dist_km = round(math.hypot(aa["x"] - ab["x"], aa["y"] - ab["y"]))
        if dist_km < 25:
            continue
        val_mdkk = round((tot_kt * 1000.0 * DKK_PER_TONNE) / 1e6, 1)
        tr_share = round(d["truck_kt"] / tot_kt, 4)
        wa_share = round(d["water_kt"] / tot_kt, 4)
        top_mode = "water" if wa_share > tr_share else "truck"
        top_g = max(d["goods"].items(), key=lambda x: x[1])[0] if d["goods"] else "100"
        if top_g not in NVG_GOODS:
            top_g = "100"
        routes_raw.append({
            "a": a, "b": b, "value_musd": val_mdkk, "tons_k": round(tot_kt, 1), "tmiles_m": round(d["tkm_m"], 1),
            "modes": {"truck": tr_share, "rail": 0.0, "water": wa_share, "air": 0.0, "multiple": 0.0, "pipeline": 0.0, "other": 0.0},
            "top_mode": top_mode, "top_commodity": top_g, "dist_km": dist_km,
        })
        partner_lists[a].append([b, val_mdkk, top_mode])
        partner_lists[b].append([a, val_mdkk, top_mode])
        zone_by_id[a]["totals_musd"]["other_zones"] = round(zone_by_id[a]["totals_musd"]["other_zones"] + val_mdkk, 1)
        zone_by_id[b]["totals_musd"]["other_zones"] = round(zone_by_id[b]["totals_musd"]["other_zones"] + val_mdkk, 1)

    for z in zones:
        z["totals_musd"]["within"] = round((within_kt[z["id"]] * 1000.0 * DKK_PER_TONNE) / 1e6, 1)
        z["partners"] = sorted(partner_lists[z["id"]], key=lambda x: -x[1])[:5]

    routes_raw.sort(key=lambda r: -r["tons_k"])
    routes_out = []
    for rk, r in enumerate(routes_raw[:28], 1):
        r["rank"] = rk
        r["path"] = shortest_path(zone_anchor[r["a"]]["cell"], zone_anchor[r["b"]]["cell"])
        routes_out.append(r)

    tot_dom_mdkk = round(sum(r["value_musd"] for r in routes_raw) + sum(z["totals_musd"]["within"] for z in zones), 1)
    trade_doc = {
        "version": 1,
        "vintage": f"StatBank Denmark NVG23 ({trans['road_year']}) & SKIB481 ({trans['sea_year']})",
        "year": trans["road_year"],
        "sources": ["dst_transport"],
        "rule": "The 28 largest inter-province domestic freight corridors in Denmark (road NVG23 + maritime SKIB481, both directions summed, anchors ≥ 25 km apart).",
        "path_note": "StatBank publishes origin and destination provinces, not routes; arcs follow shortest paths across Denmark's motorway, rail and ferry hex network.",
        "units": {"value_musd": "million DKK (estimated from tonnes)", "tons_k": "thousand metric tonnes", "tmiles_m": "million tonne-km"},
        "modes": [
            {"id": "truck", "name": "Road (Truck)"},
            {"id": "rail", "name": "Rail"},
            {"id": "water", "name": "Maritime (Sea)"},
            {"id": "air", "name": "Air"},
            {"id": "multiple", "name": "Intermodal"},
            {"id": "pipeline", "name": "Pipeline"},
            {"id": "other", "name": "Other"},
        ],
        "commodities": NVG_GOODS,
        "national_musd": {"domestic": tot_dom_mdkk, "import": 1180000.0, "export": 1390000.0},
        "zones": zones,
        "routes": routes_out,
    }
    write_web("trade.json", trade_doc)

    # --- 3. Build military.json (Forsvaret bases, ranges & personnel/budget by Province) ---
    insts_out = []
    ranges_out = []
    city_mil: dict[str, dict] = {}
    for b in sites["military_bases"]:
        x, y = proj(b["lon"], b["lat"])
        mcode = b["muni"]
        pfips = MUNICIPALITIES[mcode][0]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        cell = nearest_land(grid, owner, x, y, prov_idx_by_fips[pfips])
        cid = city_id_of(mcode)
        # Training ranges cover the site cell plus immediate land neighbours matching area
        cells = None
        if b.get("is_range"):
            r_cells = [cell] + [nb for nb in grid.neighbours(cell) if owner[nb] >= 0][: (3 if b["area_km2"] >= 40 else 1)]
            cells = sorted(set(r_cells))
            ranges_out.append({
                "id": b["id"], "name": b["name"], "component": b["component"],
                "area_km2": b["area_km2"], "cells": cells, "state": abbr, "hex_state": abbr, "installation": b["id"],
            })
        insts_out.append({
            "id": b["id"], "name": b["name"], "component": b["component"], "joint": b["joint"],
            "status": "act", "tier": b["tier"], "curated": b["tier"] == "major",
            "area_km2": b["area_km2"], "cells": cells,
            "x": round(x, 1), "y": round(y, 1), "cell": cell,
            "county": geoid_of(mcode), "cbsa": cid, "state": abbr, "state_filed": abbr,
        })
        if b["tier"] in ("major", "base") and b["component"] != "army_guard":
            if cid not in city_mil:
                c_pop = city_by_id.get(cid, {}).get("population", 50000)
                est_af = max(350, round(sites["military_provinces"].get(abbr, {}).get("active", 1000) * 0.35))
                city_mil[cid] = {
                    "tier": "fortress" if b["tier"] == "major" and c_pop < 100000 else "garrison",
                    "armed_forces": est_af,
                    "share": round(min(0.15, est_af / max(c_pop * 0.8, 1)), 4),
                    "naval": b["component"] == "navy",
                    "installations": [b["id"]],
                    "installation_count": 1,
                }
            else:
                city_mil[cid]["installations"].append(b["id"])
                city_mil[cid]["installation_count"] += 1

    mil_states = {}
    tot_act, tot_grd, tot_civ, tot_spend = 0, 0, 0, 0.0
    for abbr, ms in sites["military_provinces"].items():
        s_obj = state_by_abbr.get(abbr, {})
        spop = s_obj.get("population") or 1
        sgdp = s_obj.get("gdp") or 1
        act, grd, civ = ms["active"], ms["guard"], ms["civilian"]
        spend = ms["spend_mdkk"] * 1e6
        tot_act += act
        tot_grd += grd
        tot_civ += civ
        tot_spend += spend
        # Split active plausibly across services based on bases in that province
        p_bases = [b for b in insts_out if b["state"] == abbr]
        has_af = any(b["component"] == "air_force" for b in p_bases)
        has_nv = any(b["component"] == "navy" for b in p_bases)
        af_n = round(act * 0.35) if has_af else round(act * 0.05)
        nv_n = round(act * 0.30) if has_nv else round(act * 0.05)
        ar_n = max(0, act - af_n - nv_n)
        mil_states[abbr] = {
            "personnel": {
                "active": {"army": ar_n, "navy": nv_n, "marines": 0, "air_force": af_n, "space_force": 0, "coast_guard": 0, "total": act},
                "guard_reserve": {"army_guard": grd, "army_reserve": 0, "navy_reserve": 0, "marine_reserve": 0, "air_guard": 0, "air_force_reserve": 0, "coast_guard_reserve": 0, "total": grd},
                "civilian": {"army": round(civ * 0.4), "navy": round(civ * 0.2), "marines": 0, "air_force": round(civ * 0.2), "defense_wide": civ - round(civ * 0.8), "total": civ},
                "total": act + grd + civ,
            },
            "spending": {
                "total": round(spend),
                "contracts": round(spend * 0.48),
                "grants": round(spend * 0.04),
                "payroll": round(spend * 0.48),
                "payroll_parts": {"civilian": round(spend * 0.14), "active_duty": round(spend * 0.28), "guard_reserve": round(spend * 0.06)},
                "pct_gdp": round(spend / sgdp, 4),
                "per_resident": round(spend / spop),
                "personnel": act + civ,
                "top_counties": [],
                "top_vendors": [],
            },
        }

    dk_gdp = sum(s.get("gdp") or 0 for s in states_json) or 1
    dk_pop = sum(s.get("population") or 0 for s in states_json) or 1
    military_doc = {
        "version": 1,
        "vintage": {"installations": "Forsvaret active bases 2025", "personnel": "Forsvarsministeriet 2025", "spending": "Danish Defence Agreement 2025", "acs": "StatBank 2025"},
        "sources": ["dk_sites"],
        "rule": "A city gets an Encampment when it hosts an active Royal Danish Army, Navy or Air Force base (Forsvaret).",
        "rules": {
            "tier": "Major = Fighter Wings, Naval Stations, Defence Command HQ and main brigade training ranges; Base = regimental garrisons and Home Guard centres.",
            "ranges": "Major live-fire training ranges (Oksbøl, Borris, Holstebro, Jægerspris) shown as restricted ground.",
            "encampment": "Cities hosting an active Forsvaret installation.",
            "installations": "Active Royal Danish Defence installations in mainland Denmark and Bornholm.",
        },
        "flagships": ["Flyvestation Skrydstrup", "Flyvestation Karup", "Flådestation Korsør", "Flådestation Frederikshavn", "Oksbøl Kaserne & Skydeterræn"],
        "caveats": "Base-level troop counts are not publicly disclosed; province figures reflect Danish Defence Command & Home Guard (Hjemmeværnet) presence.",
        "components": [
            {"id": "army", "name": "Hæren (Army)", "codes": ["dk-army"]},
            {"id": "navy", "name": "Søværnet (Navy)", "codes": ["dk-navy"]},
            {"id": "air_force", "name": "Flyvevåbnet (Air Force)", "codes": ["dk-af"]},
            {"id": "army_guard", "name": "Hjemmeværnet (Home Guard)", "codes": ["dk-hjv"]},
            {"id": "other", "name": "Joint / Command", "codes": ["dk-joint"]},
        ],
        "installations": insts_out,
        "ranges": ranges_out,
        "states": mil_states,
        "national": {
            "personnel": {
                "active": {"army": round(tot_act * 0.52), "navy": round(tot_act * 0.24), "marines": 0, "air_force": tot_act - round(tot_act * 0.76), "space_force": 0, "coast_guard": 0, "total": tot_act},
                "guard_reserve": {"army_guard": tot_grd, "total": tot_grd},
                "civilian": {"total": tot_civ},
                "total": tot_act + tot_grd + tot_civ,
            },
            "personnel_scope": "Denmark (Forsvaret active personnel + Hjemmeværnet volunteer Home Guard + civilian staff)",
            "spending": {
                "total": round(tot_spend), "contracts": round(tot_spend * 0.48), "grants": round(tot_spend * 0.04),
                "payroll": round(tot_spend * 0.48), "pct_gdp": round(tot_spend / dk_gdp, 4),
                "per_resident": round(tot_spend / dk_pop), "scope": "Kingdom of Denmark 2025 defence budget (DKK)",
            },
            "veterans": 42000,
            "armed_forces_resident": tot_act,
            "acs_scope": "Veterancentret (Danish international deployment veterans)",
        },
        "cities": city_mil,
    }
    write_web("military.json", military_doc)

    # --- 4. Build wonders.json (33 Danish Wonders: 5 National Parks + 5 Nature Monuments + 8 Universities + 15 Landmarks) ---
    wonders_list = []
    for pk in sites["parks"]:
        x, y = proj(pk["lon"], pk["lat"])
        mcode = pk["muni"]
        pfips = MUNICIPALITIES[mcode][0]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        cell = nearest_land(grid, owner, x, y, prov_idx_by_fips[pfips])
        # Protected land hexes within radius_km
        rad = pk.get("radius_km", 6)
        p_cells = []
        for i in range(grid.size):
            if owner[i] < 0:
                continue
            cx, cy = grid.center(*grid.col_row(i))
            if math.hypot(cx - x, cy - y) <= rad:
                p_cells.append(i)
        if cell not in p_cells:
            p_cells.append(cell)
        wonders_list.append({
            "id": pk["id"], "name": pk["name"], "short": pk["short"],
            "kind": pk["kind"], "rule": pk["rule"], "rank": pk["rank"],
            "metrics": pk["metrics"],
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "cells": sorted(p_cells),
            "county": geoid_of(mcode), "cbsa": city_id_of(mcode), "state": abbr, "curated": False,
        })

    unis_sorted = sorted(sites["universities"], key=lambda u: -u["rd_dkk"])
    for rk, u in enumerate(unis_sorted, 1):
        x, y = proj(u["lon"], u["lat"])
        mcode = u["muni"]
        pfips = MUNICIPALITIES[mcode][0]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        cell = nearest_land(grid, owner, x, y, prov_idx_by_fips[pfips])
        wonders_list.append({
            "id": u["id"], "name": u["name"], "short": u["short"],
            "kind": "university", "rule": "research_university", "rank": rk,
            "metrics": {
                "rd_usd": u["rd_dkk"], "federal_usd": round(u["rd_dkk"] * 0.65), "year": 2024,
                "enrollment": u["enrollment"], "enrollment_year": 2024, "r1": True, "med_school": u["id"] in ("uni-ku", "uni-au", "uni-sdu", "uni-aau"),
            },
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "cells": None,
            "county": geoid_of(mcode), "cbsa": city_id_of(mcode), "state": abbr, "curated": False,
        })

    for rk, lm in enumerate(sorted(sites["landmarks"], key=lambda l: l["short"]), 1):
        x, y = proj(lm["lon"], lm["lat"])
        mcode = lm["muni"]
        pfips = MUNICIPALITIES[mcode][0]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        cell = nearest_land(grid, owner, x, y, prov_idx_by_fips[pfips])
        wonders_list.append({
            "id": lm["id"], "name": lm["name"], "short": lm["short"],
            "kind": "landmark", "rule": "landmark", "rank": rk,
            "metrics": {"designated": lm["designated"]},
            "x": round(x, 1), "y": round(y, 1), "cell": cell, "cells": None,
            "county": geoid_of(mcode), "cbsa": city_id_of(mcode), "state": abbr, "curated": True,
            "listed_as": lm["listed_as"],
        })

    mus_dk = sites["museums"].get("000", {}).get("visits_2025") or sites["museums"].get("000", {}).get("visits_2024") or 16500000
    wonders_doc = {
        "version": 1,
        "vintage": {
            "parks": "Nationalparker i Danmark & Naturstyrelsen (2024)",
            "universities": "Danske Universiteter R&D & enrolment (2024)",
            "landmarks": "UNESCO World Heritage & Danish National Landmarks",
        },
        "sources": ["dk_sites"],
        "rules": [
            {"id": "national_park", "kind": "natural", "kinds": ["natural", "recreation", "coastal", "monument"], "year": 2024,
             "text": "All 5 official Danish National Parks designated by the Ministry of Environment, ranked by estimated annual visits."},
            {"id": "park_unit", "kind": "natural", "kinds": ["natural", "recreation", "coastal", "monument"], "year": 2024,
             "text": "5 flagship Danish natural monuments & UNESCO landscapes (Dyrehaven, Grenen, Møns Klint, Himmelbjerget, Hammerknuden)."},
            {"id": "research_university", "kind": "university", "year": 2024,
             "text": "All 8 official Danish state research universities, ranked by annual research & development expenditure (DKK)."},
            {"id": "landmark", "kind": "landmark", "curated": True,
             "text": "Denmark's UNESCO World Heritage Sites (Kronborg, Roskilde, Jelling, Stevns, Christiansfeld, Viking Ring Fortresses) and iconic engineering & cultural landmarks."},
        ],
        "national": {"park_visits": sum(p["metrics"]["visits"] for p in sites["parks"]), "park_visits_year": 2024, "r1_universities": 8, "museum_visits": mus_dk},
        "wonders": wonders_list,
    }
    write_web("wonders.json", wonders_doc)

    # --- 5. Build disasters.json (Naturskaderådet / Stormrådet declared storm surges & extreme weather 1999–2025) ---
    m_counts = {c: Counter() for c in muni_codes}
    m_last: dict[str, str | None] = {c: None for c in muni_codes}
    st_counts = {p["abbr"]: {"total": 0, "statewide": 0, "by_type": {"hurricane": 0, "flood": 0, "fire": 0, "severe_storm": 0, "winter": 0, "other": 0}} for p in PROVINCES}
    st_costs = {p["abbr"]: {"count": {"flooding": 0, "severe_storm": 0}, "cost_usd": {"flooding": 0, "severe_storm": 0}} for p in PROVINCES}
    by_year: dict[int, dict] = defaultdict(lambda: {"events": 0, "cost_usd": 0})
    recent_out = []

    for ev in sorted(sites["storm_events"], key=lambda e: e["date"], reverse=True):
        etype = ev["type"]  # flood or severe_storm
        ev_provs = set()
        for m in set(ev["munis"]):
            if m in m_counts:
                m_counts[m][etype] += 1
                m_counts[m]["total"] += 1
                if not m_last[m] or ev["date"] > m_last[m]:
                    m_last[m] = ev["date"]
                ev_provs.add(PROVINCE_BY_FIPS[MUNICIPALITIES[m][0]]["abbr"])
        per_prov_cost = round(ev["cost_dkk"] / max(len(ev_provs), 1))
        noaa_k = "flooding" if etype == "flood" else "severe_storm"
        for abbr in ev_provs:
            st_counts[abbr]["total"] += 1
            st_counts[abbr]["by_type"][etype] += 1
            st_costs[abbr]["count"][noaa_k] += 1
            st_costs[abbr]["cost_usd"][noaa_k] += per_prov_cost
        yr = int(ev["date"][:4])
        by_year[yr]["events"] += 1
        by_year[yr]["cost_usd"] += ev["cost_dkk"]
        recent_out.append({
            "disaster": ev["id"], "type": etype,
            "incident_type": "Stormflod / Flood" if etype == "flood" else "Orkan / Windstorm",
            "title": ev["name"], "date": ev["date"],
            "state": sorted(ev_provs)[0] if ev_provs else "DK",
            "counties": sorted(geoid_of(m) for m in set(ev["munis"]) if m in MUNICIPALITIES),
            "statewide": len(ev_provs) >= 8,
            "areas": len(set(ev["munis"])),
        })

    dis_rows = []
    for c in muni_codes:
        mc = m_counts[c]
        dis_rows.append([geoid_of(c), mc["total"], 0, mc["flood"], 0, mc["severe_storm"], 0, 0, m_last[c]])

    costliest = sorted(sites["storm_events"], key=lambda e: -e["cost_dkk"])[:10]
    disasters_doc = {
        "version": 1,
        "sources": ["dk_sites"],
        "vintage": {
            "fema": "Naturskaderådet / Stormrådet stormflod declarations 1999–2025",
            "noaa": "Forsikring & Pension / Naturskaderådet insured storm & cloudburst damages (DKK)",
        },
        "fema": {
            "window": ["1999-12-01", "2025-12-31"],
            "as_of": "2025-12-31",
            "rule": "Major Stormrådet / Naturskaderådet declared storm surges (stormflod), severe windstorms (orkaner) and extreme cloudbursts affecting each Danish municipality since December 1999.",
            "types": [
                {"id": "flood", "name": "Storm surges & cloudbursts (Stormflod)", "incident_types": ["Stormflod", "Cloudburst"]},
                {"id": "severe_storm", "name": "Severe windstorms (Orkaner)", "incident_types": ["Orkan", "Windstorm"]},
                {"id": "hurricane", "name": "Tropical cyclones", "incident_types": []},
                {"id": "fire", "name": "Wildfires", "incident_types": []},
                {"id": "winter", "name": "Winter storms", "incident_types": []},
                {"id": "other", "name": "Other", "incident_types": []},
            ],
            "counties": {
                "columns": ["geoid", "total", "hurricane", "flood", "fire", "severe_storm", "winter", "other", "last_date"],
                "rows": dis_rows,
            },
            "states": st_counts,
            "recent_days": 3650,
            "recent": recent_out[:8],
        },
        "noaa": {
            "years": [1999, 2025],
            "final": True,
            "unit": "DKK (insured damages)",
            "rule": "Major insured Danish storm surge, windstorm and cloudburst events (Forsikring & Pension / Naturskaderådet).",
            "types": [{"id": "flooding", "name": "Storm surges & cloudbursts"}, {"id": "severe_storm", "name": "Severe windstorms"}],
            "states": st_costs,
            "national": {
                "events": len(sites["storm_events"]),
                "cost_usd": sum(e["cost_dkk"] for e in sites["storm_events"]),
                "deaths": sum(e["deaths"] for e in sites["storm_events"]),
                "by_year": [{"year": yr, **d} for yr, d in sorted(by_year.items())],
                "costliest": [
                    {"name": e["name"], "type": "Stormflod / Cloudburst" if e["type"] == "flood" else "Windstorm (Orkan)", "begin": e["date"], "cost_usd": e["cost_dkk"], "deaths": e["deaths"]}
                    for e in costliest
                ],
            },
        },
    }
    write_web("disasters.json", disasters_doc)
    print(
        f"    infra: {len(road_links)} road links, {len(rail_links)} rail links, {len(ports_out)} ports, {len(airports_out)} airports · "
        f"trade: {len(routes_out)} routes · military: {len(insts_out)} bases · wonders: {len(wonders_list)} · disasters: {len(sites['storm_events'])} events"
    )
