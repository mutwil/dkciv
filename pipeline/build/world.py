"""Build Denmark's hex map: _world interim and web/data/world.json.

Projects Denmark (including Bornholm in its true Baltic position) with an Albers
equal-area conic projection onto a 2.5 km-radius hex grid (~5 km corner to corner,
~16.2 km² per hex), classifying land/water, provinces (11 Landsdele), municipalities
(98 Kommuner), ETOPO1 relief & sea depth, ESA WorldCover 2021 land cover, and rivers.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np

from ..core.geo import Albers, MapProjection, Shape, ShapeIndex
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, save_interim, write_web

REQUIRES = ["dk_boundaries", "natural_earth", "etopo", "worldcover"]
PRODUCES = ["_world", "world.json"]

HEX_RADIUS_KM = 2.5
MARGIN_KM = 38.0
WATER, FOREIGN = -1, -2

LAND, OCEAN, COAST, LAKE = range(4)
COAST_DEPTH_M = -45  # Baltic/Kattegat/North Sea shelf threshold so deep Skagerrak & Bornholm Deep contrast with straits

WATER_TABLE = [
    {"id": LAND, "name": "Land", "rule": "At least 4 of the hex's 7 sample points fall on Danish municipality outlines or Natural Earth neighbouring land (Sweden, Germany, Norway)."},
    {"id": OCEAN, "name": "Deep sea", "color": "#163858", "rule": "Sea deeper than 45 m (Skagerrak, Norwegian Trench, Bornholm Deep) and not adjacent to land."},
    {"id": COAST, "name": "Coastal waters", "color": "#2b6b94", "rule": "Sea adjacent to land or shallower than 45 m (North Sea shelf, Kattegat, Belt Seas, Øresund, Limfjorden, Wadden Sea)."},
    {"id": LAKE, "name": "Lake", "color": "#3c85b4", "rule": "Inland lake hex (Natural Earth 1:10m lakes, e.g. Arresø, Esrum Sø, Mossø, Stadil Fjord)."},
]

FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
RELIEF_TABLE = [
    {"id": FLAT, "name": "Lowlands", "rule": "Elevation mean under 45 m and spread (SD) under 14 m (coastal plains, West Jutland outwash plains, Lolland-Falster)."},
    {"id": HILLS, "name": "Moraine hills", "rule": "Elevation mean ≥ 45 m or SD ≥ 14 m (East Jutland glacial ridge, Søhøjlandet, Mols Bjerge, Rebild, Svanninge Bakker, Bornholm)."},
    {"id": MOUNTAINS, "name": "High ridges & cliffs", "rule": "Elevation SD ≥ 30 m or max ≥ 115 m (Møllehøj/Himmelbjerget highlands, Møns Klint, Bornholm granite highlands)."},
    {"id": PEAKS, "name": "Alpine peaks", "rule": "Above 500 m (none in Denmark; appears only in southern Norway if within frame)."},
]

URBAN_MIN_PCT = 22
COVER = [
    (1, "forest_deciduous", "Beech & broadleaf forest", "#4d7d36", [10], "ESA WorldCover tree cover (10) in broadleaf-dominant eastern Denmark (beech & oak woodlands)."),
    (2, "forest_evergreen", "Conifer plantation", "#325e3b", [10], "ESA WorldCover tree cover (10) in western/northern Jutland dune & heath plantations."),
    (3, "forest_mixed", "Mixed forest", "#42703d", [10], "ESA WorldCover tree cover (10) in mixed transition zones (incl. Bornholm Almindingen)."),
    (4, "scrub", "Heath & moorland", "#a89468", [20], "ESA WorldCover shrubland (20): Jutland heaths (hede) and coastal scrub."),
    (5, "grassland", "Grassland & meadow", "#98b058", [30], "ESA WorldCover grassland (30): coastal meadows, commons and parks."),
    (6, "pasture", "Pasture", "#88ad4e", [30], "Grazed meadows and permanent grassland."),
    (7, "cropland", "Farmland", "#c6ba52", [40], "ESA WorldCover cropland (40): Denmark's cultivated agricultural heartland (~60% of land)."),
    (8, "wetland", "Wetland & marsh", "#4d8a6e", [90, 95], "ESA WorldCover wetland (90): Wadden Sea salt marshes, bogs and fens."),
    (9, "urban", "Urban", "#8a8378", [50], f"ESA WorldCover built-up (50) is ≥ {URBAN_MIN_PCT}% of land samples in the hex."),
    (10, "barren", "Dunes & cliffs", "#cab994", [60], "ESA WorldCover bare/sparse vegetation (60): North Sea coastal dunes (klitter), beaches & chalk/granite cliffs."),
    (11, "ice", "Ice & snow", "#e8eef2", [70], "Perennial snow and ice (none in Denmark)."),
]

# Major real Danish waterways to ensure crisp representation alongside Natural Earth rivers
DK_EXTRA_RIVERS = [
    ("Gudenå", 1, [(9.20, 55.89), (9.45, 55.98), (9.68, 56.08), (9.56, 56.17), (9.69, 56.28), (9.80, 56.37), (10.04, 56.46), (10.22, 56.51)]),
    ("Skjern Å", 2, [(9.22, 55.90), (8.98, 55.94), (8.72, 55.95), (8.50, 55.94), (8.36, 55.91)]),
    ("Storå", 2, [(9.14, 56.18), (8.92, 56.28), (8.62, 56.36), (8.38, 56.35), (8.29, 56.36)]),
    ("Varde Å", 3, [(8.82, 55.66), (8.62, 55.64), (8.48, 55.62), (8.32, 55.58)]),
    ("Suså", 2, [(11.86, 55.31), (11.67, 55.38), (11.58, 55.34), (11.66, 55.28), (11.76, 55.23), (11.73, 55.18)]),
    ("Odense Å", 2, [(10.25, 55.18), (10.32, 55.29), (10.38, 55.39), (10.45, 55.44)]),
    ("Kongeå", 3, [(9.24, 55.43), (8.96, 55.42), (8.68, 55.39)]),
    ("Karup Å", 3, [(9.28, 56.25), (9.16, 56.34), (9.08, 56.46), (9.04, 56.56)]),
    ("Vidå", 3, [(9.15, 54.91), (8.87, 54.93), (8.67, 54.96)]),
    ("Lindenborg Å", 3, [(9.82, 56.78), (9.96, 56.88), (10.11, 56.98)]),
]


def _classify_relief(mean: float, std: float, mx: float) -> int:
    if mean >= 500:
        return PEAKS
    if std >= 30 or mx >= 115:
        return MOUNTAINS
    if std >= 14 or mean >= 45:
        return HILLS
    return FLAT


def _simplify(points: list[tuple[float, float]], min_km: float) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return points
    out = [points[0]]
    for p in points[1:-1]:
        if math.dist(p, out[-1]) >= min_km:
            out.append(p)
    out.append(points[-1])
    return out


def _clip_segment(p, q, w, h):
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, x0), (dx, w - x0), (-dy, y0), (dy, h - y0)):
        if pk == 0:
            if qk < 0:
                return None
            continue
        t = qk / pk
        if pk < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


def _sample_worldcover(wc_meta: dict, tiles_npz: dict, lon: float, lat: float) -> int:
    gn = wc_meta["grid_n"]
    for t in wc_meta["tiles"]:
        lo0, la0 = t["lon0"], t["lat0"]
        if lo0 <= lon < lo0 + 3.0 and la0 <= lat < la0 + 3.0:
            arr = tiles_npz[t["code"]]
            ix = min(gn - 1, max(0, int((lon - lo0) / 3.0 * gn)))
            iy = min(gn - 1, max(0, int((la0 + 3.0 - lat) / 3.0 * gn)))
            return int(arr[iy, ix])
    return 0


def build() -> None:
    bnd = load_interim("dk_boundaries")
    ne = load_interim("natural_earth")
    etopo = load_interim("etopo")
    wc = load_interim("worldcover")

    # 1. Build Denmark Albers projection around all 98 municipalities (including Bornholm!)
    albers = Albers()
    all_pts = [albers(lo, la) for m in bnd["municipalities"] for r in m["rings"] for lo, la in r]
    min_x = min(p[0] for p in all_pts)
    max_x = max(p[0] for p in all_pts)
    min_y = min(p[1] for p in all_pts)
    max_y = max(p[1] for p in all_pts)

    proj = MapProjection(min_x=min_x, max_y=max_y, margin=MARGIN_KM)
    width = round((max_x - min_x) + 2 * MARGIN_KM, 1)
    height = round((max_y - min_y) + 2 * MARGIN_KM, 1)
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"    Map {width:.0f}×{height:.0f} km → {grid.cols}×{grid.rows} = {grid.size:,} hexes (R={HEX_RADIUS_KM} km)")

    # 2. Project polygons into ShapeIndex
    provinces = bnd["provinces"]
    prov_idx_by_fips = {p["fips"]: i for i, p in enumerate(provinces)}
    munis = bnd["municipalities"]
    muni_shapes = [Shape([[proj(lo, la) for lo, la in r] for r in m["rings"]]) for m in munis]
    muni_index = ShapeIndex(muni_shapes, cell_km=15.0)
    muni_prov = [prov_idx_by_fips[m["province"]] for m in munis]

    foreign_shapes = [Shape([[proj(lo, la) for lo, la in r] for r in c["rings"]]) for c in ne["countries"]]
    foreign_index = ShapeIndex(foreign_shapes, cell_km=25.0)

    lake_shapes = [Shape([[proj(lo, la) for lo, la in r] for r in lk["rings"]]) for lk in ne["lakes"]]
    lake_index = ShapeIndex(lake_shapes, cell_km=20.0)

    # 3. Classify every hex using 7 sample points (centre + 6 at 0.62R)
    R = grid.radius
    offsets = [(0.0, 0.0)] + [
        (0.62 * R * math.cos(math.radians(60 * k)), 0.62 * R * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]
    n = grid.size
    owner = [WATER] * n
    county = [-1] * n
    county_samples: list[list[int]] = [[] for _ in range(n)]
    water = [OCEAN] * n

    for i in range(n):
        col, row = grid.col_row(i)
        cx, cy = grid.center(col, row)
        dk_hits: list[int] = []
        for_hits = 0
        lake_hits = 0
        for dx, dy in offsets:
            px, py = cx + dx, cy + dy
            m = muni_index.locate(px, py)
            if m >= 0:
                dk_hits.append(m)
            else:
                dk_hits.append(-1)
                if foreign_index.locate(px, py) >= 0:
                    for_hits += 1
                elif lake_index.locate(px, py) >= 0:
                    lake_hits += 1
        n_dk = sum(1 for m in dk_hits if m >= 0)
        if n_dk >= 4 or (dk_hits[0] >= 0 and n_dk >= 3):
            # Danish land! Centre wins if Danish, else majority Danish municipality
            chosen_m = dk_hits[0] if dk_hits[0] >= 0 else Counter(m for m in dk_hits if m >= 0).most_common(1)[0][0]
            county[i] = chosen_m
            owner[i] = muni_prov[chosen_m]
            county_samples[i] = dk_hits
            water[i] = LAND
        elif for_hits >= 4 or (for_hits >= 3 and n_dk == 0 and foreign_index.locate(cx, cy) >= 0):
            owner[i] = FOREIGN
            water[i] = LAND
        elif lake_hits >= 3:
            water[i] = LAKE
        else:
            water[i] = OCEAN

    # Ensure every tiny island municipality (e.g. Fanø, Læsø, Samsø, Ærø) has at least 1 land cell
    owned_munis = {county[i] for i in range(n) if county[i] >= 0}
    for m_idx, m in enumerate(munis):
        if m_idx not in owned_munis:
            px, py = proj(m["lon"], m["lat"])
            c = grid.cell_at(px, py)
            if 0 <= c < n and owner[c] < 0:
                owner[c] = muni_prov[m_idx]
                county[c] = m_idx
                county_samples[c] = [m_idx] * 7
                water[c] = LAND

    # 4. ETOPO1 elevation & bathymetry per hex
    et_buckets: dict[int, list[int]] = defaultdict(list)
    for la, lo, al in zip(etopo["lat"], etopo["lon"], etopo["alt"]):
        px, py = proj(lo, la)
        if 0 <= px <= width and 0 <= py <= height:
            c = grid.cell_at(px, py)
            if 0 <= c < n:
                et_buckets[c].append(al)

    elev = [0] * n
    elev_max = [0] * n
    relief = [FLAT] * n

    for i in range(n):
        pts = et_buckets.get(i)
        if not pts:
            # Pull from immediate neighbours if sparse
            pts = [a for nb in grid.neighbours(i) for a in et_buckets.get(nb, ())]
        if water[i] != LAND:
            neg = [a for a in pts if a <= 0] if pts else []
            if water[i] == LAKE:
                elev[i] = min(0, int(round(sum(pts) / len(pts)))) if pts else 0
            else:
                elev[i] = int(round(sum(neg) / len(neg))) if neg else -25
            elev_max[i] = 0
            relief[i] = FLAT
        else:
            pos = [a for a in pts if a >= -5] if pts else [10]
            if not pos:
                pos = pts or [5]
            mean_e = sum(pos) / len(pos)
            var = sum((a - mean_e) ** 2 for a in pos) / len(pos)
            std_e = math.sqrt(var)
            mx_e = max(pos)
            elev[i] = max(0, int(round(mean_e)))
            elev_max[i] = max(0, int(round(mx_e)))
            relief[i] = _classify_relief(mean_e, std_e, mx_e)

    # Mark coastal shelf water hexes (adjacent to any land OR shallower than COAST_DEPTH_M)
    for i in range(n):
        if water[i] == OCEAN:
            if elev[i] >= COAST_DEPTH_M or any(water[nb] == LAND for nb in grid.neighbours(i)):
                water[i] = COAST

    # 5. ESA WorldCover 2021 land cover sampled on a 19-point lattice per Danish land hex
    wc_npz = dict(np.load(wc["npz"]))
    sub_pts = [(0.0, 0.0)]
    for ring_r, k_n in ((0.38, 6), (0.72, 12)):
        for k in range(k_n):
            ang = 2 * math.pi * k / k_n
            sub_pts.append((ring_r * R * math.cos(ang), ring_r * R * math.sin(ang)))

    cover = [0] * n
    pct = {k: [0] * n for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland", "developed")}

    for i in range(n):
        if owner[i] < 0:
            continue
        col, row = grid.col_row(i)
        cx, cy = grid.center(col, row)
        counts = Counter()
        for dx, dy in sub_pts:
            lo, la = proj.inverse(cx + dx, cy + dy)
            cls = _sample_worldcover(wc, wc_npz, lo, la)
            if cls > 0 and cls != 80:  # ignore permanent water & nodata
                counts[cls] += 1
        land_n = sum(counts.values())
        if not land_n:
            cover[i] = 7  # cropland fallback
            pct["crop"][i] = 100
            continue
        lo_c, la_c = proj.inverse(cx, cy)
        p_for = round(100 * counts[10] / land_n)
        p_shr = round(100 * counts[20] / land_n)
        p_gra = round(100 * counts[30] / land_n)
        p_crp = round(100 * counts[40] / land_n)
        p_dev = round(100 * counts[50] / land_n)
        p_bar = round(100 * counts[60] / land_n)
        p_wet = round(100 * (counts[90] + counts[95]) / land_n)
        # Split grassland lightly into meadow vs pasture for visual richness in Denmark
        p_pas = round(p_gra * 0.45)
        p_grs = p_gra - p_pas
        # Ensure sum <= 100
        tot_p = p_for + p_crp + p_pas + p_grs + p_shr + p_wet + p_dev
        if tot_p > 100:
            scale = 100.0 / tot_p
            p_for = int(p_for * scale)
            p_crp = int(p_crp * scale)
            p_pas = int(p_pas * scale)
            p_grs = int(p_grs * scale)
            p_shr = int(p_shr * scale)
            p_wet = int(p_wet * scale)
            p_dev = int(p_dev * scale)

        pct["forest"][i] = p_for
        pct["crop"][i] = p_crp
        pct["pasture"][i] = p_pas
        pct["grass"][i] = p_grs
        pct["shrub"][i] = p_shr
        pct["wetland"][i] = p_wet
        pct["developed"][i] = p_dev

        if p_dev >= URBAN_MIN_PCT:
            cover[i] = 9
        else:
            groups = [
                ("crop", counts[40]),
                ("forest", counts[10]),
                ("grass", counts[30]),
                ("wetland", counts[90] + counts[95]),
                ("scrub", counts[20]),
                ("barren", counts[60]),
            ]
            best = max(groups, key=lambda x: x[1])[0]
            if best == "forest":
                # West & North Jutland plantations are spruce/pine conifer; Bornholm mixed; East DK beech broadleaf
                if lo_c < 9.15 or la_c > 57.15:
                    cover[i] = 2
                elif lo_c > 14.0:
                    cover[i] = 3
                else:
                    cover[i] = 1
            elif best == "crop":
                cover[i] = 7
            elif best == "grass":
                cover[i] = 6 if (i % 3 == 0) else 5
            elif best == "wetland":
                cover[i] = 8
            elif best == "scrub":
                cover[i] = 4
            else:
                cover[i] = 10

    # 6. Rivers (Natural Earth Europe + major Danish rivers, clipped to world rectangle)
    rivers = []
    all_river_lines = [
        (rv["name"], rv["rank"], rv["line"])
        for rv in ne["rivers"]
        if rv.get("featurecla") != "Lake Centerline"
    ] + DK_EXTRA_RIVERS
    for name, rank, line in all_river_lines:
        proj_pts = [proj(lo, la) for lo, la in line]
        cur: list[tuple[float, float]] = []
        for a, b in zip(proj_pts, proj_pts[1:]):
            seg = _clip_segment(a, b, width, height)
            if seg is None:
                if len(cur) >= 2:
                    simp = _simplify(cur, 1.0)
                    if len(simp) >= 2:
                        rivers.append({"name": name or "", "rank": int(rank), "pts": [round(v, 1) for pt in simp for v in pt]})
                cur = []
            else:
                if not cur or math.dist(cur[-1], seg[0]) > 0.5:
                    if len(cur) >= 2:
                        simp = _simplify(cur, 1.0)
                        if len(simp) >= 2:
                            rivers.append({"name": name or "", "rank": int(rank), "pts": [round(v, 1) for pt in simp for v in pt]})
                    cur = [seg[0], seg[1]]
                else:
                    cur.append(seg[1])
        if len(cur) >= 2:
            simp = _simplify(cur, 1.0)
            if len(simp) >= 2:
                rivers.append({"name": name or "", "rank": int(rank), "pts": [round(v, 1) for pt in simp for v in pt]})

    dk_land = sum(1 for o in owner if o >= 0)
    for_land = sum(1 for o in owner if o == FOREIGN)
    cov_counts = Counter(cover[i] for i in range(n) if owner[i] >= 0)
    rel_counts = Counter(relief[i] for i in range(n) if owner[i] >= 0)
    print(f"    DK land: {dk_land:,} hexes · foreign land: {for_land:,} · rivers: {len(rivers)}")
    print(f"    Cover mix: {dict(cov_counts)} · Relief mix: {dict(rel_counts)}")

    world_doc = {
        "version": 2,
        "grid": grid.to_dict(),
        "projection": proj.to_dict(),
        "width": width,
        "height": height,
        "margin": MARGIN_KM,
        "owner": owner,
        "county": county,
        "elev": elev,
        "elev_max": elev_max,
        "water": water,
        "relief": relief,
        "cover": cover,
        "pct": pct,
        "tables": {
            "water": WATER_TABLE,
            "relief": RELIEF_TABLE,
            "cover": [
                {"id": 0, "key": "none", "name": "Unknown"},
                *[
                    {"id": cid, "key": key, "name": name, "color": color, "wc": codes, "rule": rule}
                    for cid, key, name, color, codes, rule in COVER
                ],
            ],
        },
        "states": [{"fips": p["fips"], "abbr": p["abbr"], "name": p["name"]} for p in provinces],
        "counties": [{"geoid": m["geoid"], "name": f"{m['name']} Kommune"} for m in munis],
        "rivers": rivers,
    }
    write_web("world.json", world_doc)

    save_interim(
        "_world",
        {
            "grid": grid.to_dict(),
            "projection": proj.to_dict(),
            "width": width,
            "height": height,
            "margin": MARGIN_KM,
            "owner": owner,
            "county": county,
            "county_samples": county_samples,
            "states": [p["fips"] for p in provinces],
            "state_abbrs": [p["abbr"] for p in provinces],
            "counties": [m["geoid"] for m in munis],
            "muni_codes": [m["code"] for m in munis],
            "water": water,
            "cover": cover,
            "pct": pct,
            "rivers": rivers,
        },
    )
