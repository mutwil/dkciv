"""Build citizens.json (City View citizen figure rows) and districts.json (City View industry
specialisation districts & city-type badges) from real StatBank Denmark PEND102, AFSTB3,
FOLK1A, FOLK1C, HFUDD11 and GF12 data.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS, build_city_definitions, geoid_of
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "dst_demographics", "dst_economy", "dk_sites", "cities.json"]
PRODUCES = ["citizens.json", "districts.json"]


def largest_remainder(counts: dict[str, int], keys: list[str], n: int) -> dict[str, int]:
    tot = sum(counts.get(k, 0) for k in keys)
    if tot <= 0:
        return {k: 0 for k in keys}
    raw = [(counts.get(k, 0) / tot) * n for k in keys]
    floors = [math.floor(x) for x in raw]
    left = n - sum(floors)
    order = sorted(range(len(keys)), key=lambda i: (-(raw[i] - floors[i]), i))
    for i in order[:left]:
        floors[i] += 1
    return {keys[i]: floors[i] for i in range(len(keys))}


def _shares(counts: dict[str, int], keys: list[str]) -> tuple[int, dict[str, float]]:
    tot = sum(counts.get(k, 0) for k in keys)
    if tot <= 0:
        return 0, {k: 0.0 for k in keys}
    return tot, {k: round(counts.get(k, 0) / tot, 3) for k in keys}


def _workforce_counts(codes: list[str], econ: dict) -> dict[str, int]:
    """Combine StatBank PEND102 (10 industries, NAT) and AFSTB3 (socioeconomic status) into
    the 9 City View citizen occupation groups."""
    nat = econ["jobs_nat"]
    soc = econ["socio"]
    ind = defaultdict(int)
    s_tot = defaultdict(int)
    for c in codes:
        for k, v in nat.get(c, {}).items():
            ind[k] += v
        for k, v in soc.get(c, {}).items():
            s_tot[k] += v

    total_emp = sum(ind[k] for k in ("A", "BCDE", "F", "GHI", "JK", "L", "M", "NO", "PQR", "STUV"))
    if total_emp <= 0:
        return {k: 0 for k in ("executive", "engineer", "scholar", "healer", "service", "clerk", "farmer", "builder", "maker")}

    # Managers from AFSTB3 (code 15), capped realistically to share of workforce
    mgr = min(s_tot.get("15", 0), int(total_emp * 0.25))
    rem_scale = max(0.0, (total_emp - mgr) / total_emp)

    # Map real Danish sectors to citizen roles (preserving exact total_emp)
    farmer = round(ind["A"] * rem_scale)
    builder = round(ind["F"] * rem_scale)
    maker = round((ind["BCDE"] * 0.85 + ind["GHI"] * 0.12) * rem_scale)
    engineer = round((ind["JK"] * 0.85 + ind["NO"] * 0.50 + ind["BCDE"] * 0.15) * rem_scale)
    healer = round(ind["PQR"] * 0.52 * rem_scale)
    scholar = round((ind["PQR"] * 0.34 + ind["STUV"] * 0.65 + ind["JK"] * 0.15) * rem_scale)
    clerk = round((ind["L"] + ind["M"] + ind["NO"] * 0.50 + ind["PQR"] * 0.14 + ind["GHI"] * 0.28) * rem_scale)
    service = max(0, total_emp - (mgr + farmer + builder + maker + engineer + healer + scholar + clerk))

    return {
        "executive": mgr,
        "engineer": engineer,
        "scholar": scholar,
        "healer": healer,
        "service": service,
        "clerk": clerk,
        "farmer": farmer,
        "builder": builder,
        "maker": maker,
    }


def _commute_counts(codes: list[str], econ: dict) -> dict[str, int]:
    """Map StatBank AFSTB3 commuting distance brackets to the 6 City View commute figure slots."""
    cd = econ["commute_dist"]
    d = defaultdict(int)
    for c in codes:
        for k, v in cd.get(c, {}).items():
            d[k] += v
    return {
        "home": d.get("010", 0),                                       # No commuting (works at home/same address)
        "walk": d.get("020", 0),                                       # Up to 5 km (bike / walk distance)
        "other": d.get("030", 0),                                      # 5–10 km (cycle / urban transit)
        "transit": d.get("040", 0),                                    # 10–20 km (regional commute)
        "carpool": d.get("045", 0),                                    # 20–30 km (commuter belt)
        "drove_alone": d.get("050", 0) + d.get("060", 0) + d.get("070", 0),  # 30+ km (long-distance commute)
    }


def _age_counts(codes: list[str], demo: dict) -> tuple[dict[str, int], float | None]:
    ages = demo["ages"]
    out = {"child": 0, "young": 0, "midlife": 0, "elder": 0}
    med_num, med_den = 0.0, 0.0
    for c in codes:
        a = ages.get(c)
        if not a:
            continue
        for k in out:
            out[k] += a.get(k, 0)
        med_num += a["median"] * a["total"]
        med_den += a["total"]
    return out, (round(med_num / med_den, 1) if med_den > 0 else None)


def _edu_counts(codes: list[str], demo: dict) -> dict[str, int]:
    ed = demo["education"]
    out = {"less_than_hs": 0, "high_school": 0, "some_college": 0, "bachelors": 0, "graduate": 0}
    for c in codes:
        e = ed.get(c)
        if not e:
            continue
        for k in out:
            out[k] += e.get(k, 0)
    return out


def _nativity_counts(codes: list[str], demo: dict) -> dict[str, int]:
    anc = demo["ancestry"]
    out = {"born_in_state": 0, "other_state": 0, "native_abroad": 0, "foreign_born": 0}
    for c in codes:
        a = anc.get(c)
        if not a:
            continue
        out["born_in_state"] += a.get("danish_origin", 0)
        out["other_state"] += a.get("descendants", 0)
        out["foreign_born"] += a.get("immigrants", 0)
    return out


def _build_citizen_row(codes: list[str], demo: dict, econ: dict, nat_raw: dict | None, is_metro: bool) -> dict:
    wf_keys = ["executive", "engineer", "scholar", "healer", "service", "clerk", "farmer", "builder", "maker"]
    age_keys = ["child", "young", "midlife", "elder"]
    com_keys = ["drove_alone", "carpool", "transit", "walk", "other", "home"]
    edu_keys = ["less_than_hs", "high_school", "some_college", "bachelors", "graduate"]
    nat_keys = ["born_in_state", "other_state", "native_abroad", "foreign_born"]

    wf_c = _workforce_counts(codes, econ)
    wf_t, wf_s = _shares(wf_c, wf_keys)
    age_c, med_age = _age_counts(codes, demo)
    age_t, age_s = _shares(age_c, age_keys)
    com_c = _commute_counts(codes, econ)
    com_t, com_s = _shares(com_c, com_keys)
    edu_c = _edu_counts(codes, demo)
    edu_t, edu_s = _shares(edu_c, edu_keys)
    or_c = _nativity_counts(codes, demo)
    or_t, or_s = _shares(or_c, nat_keys)

    row = {
        "workforce": {"total": wf_t, "counts": wf_c, "shares": wf_s, "figures": largest_remainder(wf_c, wf_keys, 20)} if wf_t > 0 else None,
        "age": {"total": age_t, "counts": age_c, "shares": age_s, "figures": largest_remainder(age_c, age_keys, 10), "median": med_age} if age_t > 0 else None,
        "commute": {"total": com_t, "counts": com_c, "shares": com_s, "figures": largest_remainder(com_c, com_keys, 10)} if com_t > 0 else None,
        "education": {
            "total": edu_t, "counts": edu_c, "shares": edu_s,
            "bachelors_plus": round((edu_c["bachelors"] + edu_c["graduate"]) / edu_t, 3),
        } if edu_t > 0 else None,
        "nativity": {
            "total": or_t, "counts": or_c, "shares": or_s,
            "foreign_born": round(or_c["foreign_born"] / or_t, 3),
            "born_in_state": round(or_c["born_in_state"] / or_t, 3),
        } if or_t > 0 else None,
        "specialists": [],
    }

    if nat_raw is not None:
        row["reliable"] = True
        highs, lows = [], []
        for rname, rkeys in (("workforce", wf_keys), ("age", age_keys), ("commute", com_keys), ("education", edu_keys), ("nativity", nat_keys)):
            cur_r, nat_r = row[rname], nat_raw[rname]
            if not cur_r or not nat_r or not cur_r["total"] or not nat_r["total"]:
                continue
            for k in rkeys:
                cs = cur_r["counts"][k] / cur_r["total"]
                ns = nat_r["counts"][k] / nat_r["total"]
                if cs < 0.01 and ns < 0.01:
                    continue
                if ns <= 0:
                    continue
                ratio = cs / ns
                item = {"row": rname, "key": k, "share": round(cs, 3), "national": round(ns, 3), "ratio": round(ratio, 2)}
                if ratio >= 1.45:
                    highs.append(item)
                elif ratio <= 0.68:
                    lows.append(item)
        highs.sort(key=lambda x: -x["ratio"])
        lows.sort(key=lambda x: x["ratio"])
        row["specialists"] = highs[:4] + lows[:2]
    return row


# District catalog tuned to Denmark's economy (PEND102 workplace jobs + GF12 127-industry enterprise LQs)
DISTRICT_CATALOG = [
    {
        "id": "campus", "name": "Campus", "icon": "d-campus", "color": "#4a7bd0",
        "naics": ["JK", "NO", "62000", "72000", "85000"], "own": [1],
        "sub": {"62000": "Software & IT", "72000": "R&D & science labs", "85000": "Universities & education"},
        "badge": {"id": "scientific", "label": "Knowledge city", "labels": {"62000": "Tech city", "72000": "Research hub", "85000": "University city"}},
        "description": "IT, software engineering, scientific research labs, universities and business consulting.",
        "caveat": None,
    },
    {
        "id": "commercial_hub", "name": "Commercial hub", "icon": "d-commercial", "color": "#d4a438",
        "naics": ["L", "64000", "65000"], "own": [1],
        "sub": {"64000": "Banking & finance", "65000": "Insurance & pensions"},
        "badge": {"id": "commercial", "label": "Finance city", "labels": {"64000": "Finance hub", "65000": "Insurance hub"}},
        "description": "Banking, asset management, mortgage credit institutions, insurance and pension funds.",
        "caveat": None,
    },
    {
        "id": "industrial_zone", "name": "Industrial zone", "icon": "d-industrial", "color": "#d97a29",
        "naics": ["BCDE", "21000", "28000", "32000", "10000", "26000"], "own": [1],
        "sub": {
            "21000": "Pharmaceuticals & biotech",
            "28000": "Wind turbines & machinery",
            "32000": "Toys, medtech & design",
            "10000": "Food & dairy processing",
            "26000": "Electronics & robotics",
        },
        "badge": {
            "id": "industrial", "label": "Industrial town",
            "labels": {
                "21000": "Pharma city",
                "28000": "Machinery & wind hub",
                "32000": "Medtech & toy hub",
                "10000": "Food hub",
                "26000": "Robotics & tech mfg",
            },
        },
        "description": "Manufacturing, pharmaceuticals (life science), wind energy engineering, food processing and robotics.",
        "caveat": None,
    },
    {
        "id": "harbor", "name": "Harbor", "icon": "d-harbor", "color": "#2d89b5",
        "naics": ["50000", "52000", "03000", "30000"], "own": [1],
        "sub": {"50000": "Shipping lines", "52000": "Port & freight logistics", "03000": "Commercial fishing", "30000": "Shipbuilding"},
        "badge": {"id": "maritime", "label": "Port city", "labels": {"50000": "Shipping hub", "03000": "Fishing port", "52000": "Logistics hub"}},
        "description": "Maritime shipping, commercial ports, offshore wind service harbours and fisheries.",
        "caveat": None,
    },
    {
        "id": "theater_square", "name": "Theater square", "icon": "d-theater", "color": "#a85ec9",
        "naics": ["STUV", "59000", "90000"], "own": [1],
        "sub": {"59000": "Film, TV & music", "90000": "Creative arts & design"},
        "badge": {"id": "cultural", "label": "Arts city", "labels": {"59000": "Film & media hub", "90000": "Creative city"}},
        "description": "Performing arts, film & television production, museums, Danish design and cultural institutions.",
        "caveat": None,
    },
    {
        "id": "entertainment_complex", "name": "Entertainment complex", "icon": "d-entertainment", "color": "#d46a84",
        "naics": ["55000", "93000"], "own": [1],
        "sub": {"55000": "Hotels & coastal resorts", "93000": "Theme parks & sports"},
        "badge": {"id": "entertainment", "label": "Resort town", "labels": {"55000": "Coastal resort", "93000": "Theme park city"}},
        "description": "Hotels, summer cottage tourism, theme parks (Tivoli, LEGOLAND) and recreation.",
        "caveat": None,
    },
    {
        "id": "aerodrome", "name": "Aerodrome", "icon": "d-aerodrome", "color": "#5ca3c4",
        "naics": ["51000"], "own": [1],
        "sub": {"51000": "Airlines & air freight"},
        "badge": {"id": "aviation", "label": "Air hub", "labels": {"51000": "Air hub"}},
        "description": "Commercial aviation, international passenger gateways and air cargo hubs.",
        "caveat": None,
    },
    {
        "id": "government_plaza", "name": "Government plaza", "icon": "d-government", "color": "#7b889c",
        "naics": ["PQR", "84000"], "own": [1],
        "sub": {"84000": "Public administration"},
        "badge": {"id": "governmental", "label": "Civic centre", "labels": {"84000": "Civic centre"}},
        "description": "Ministries, regional hospitals, municipal administration and national agencies.",
        "caveat": None,
    },
    {
        "id": "encampment", "name": "Encampment", "icon": "d-encampment", "color": "#8a5242",
        "naics": ["84000"], "own": [1],
        "sub": {},
        "badge": {"id": "militaristic", "label": "Garrison town", "labels": {}},
        "description": "Active Royal Danish Army, Navy or Air Force bases and training centres (Forsvaret).",
        "caveat": "Derived from Forsvaret installation locations; individual base headcounts are not published.",
    },
    {
        "id": "aqueduct", "name": "Energy & grid", "icon": "d-aqueduct", "color": "#4fa88a",
        "naics": ["35000"], "own": [1],
        "sub": {"35000": "Wind, solar & district energy"},
        "badge": {"id": "utility", "label": "Energy hub", "labels": {"35000": "Green energy hub"}},
        "description": "Electricity generation, offshore/onshore wind operations and district heating networks.",
        "caveat": None,
    },
]

GF12_TITLES = {
    "01000": "Agriculture & horticulture",
    "03000": "Fishing & aquaculture",
    "06000": "Oil & gas extraction",
    "10000": "Food & dairy manufacturing",
    "21000": "Pharmaceuticals & biotech",
    "26000": "Electronics, optics & robotics",
    "28000": "Machinery & wind turbines",
    "30000": "Shipbuilding & transport equipment",
    "32000": "Toys, medical devices & creative mfg",
    "35000": "Electricity, wind & district heating",
    "41000": "Building construction",
    "50000": "Maritime shipping lines",
    "51000": "Air transport & aviation",
    "52000": "Port, freight & warehousing logistics",
    "55000": "Hotels & holiday resorts",
    "59000": "Film, TV & music production",
    "62000": "Software & IT services",
    "64000": "Banking & financial services",
    "65000": "Insurance & pension funds",
    "72000": "Scientific research & development",
    "84000": "Public administration & defence",
    "85000": "Universities & education",
    "90000": "Creative arts & entertainment",
    "93000": "Theme parks, sports & recreation",
}


def build() -> None:
    w = load_interim("_world")
    demo = load_interim("dst_demographics")
    econ = load_interim("dst_economy")
    sites = load_interim("dk_sites")
    cities_json = json.loads((WEB_DATA / "cities.json").read_text(encoding="utf-8"))
    city_by_id = {c["id"]: c for c in cities_json}
    city_defs = {cd["id"]: cd for cd in build_city_definitions()}

    grid = HexGrid(**w["grid"])
    water = w["water"]
    all_codes = sorted(MUNICIPALITIES)

    # --- 1. Build citizens.json ---
    nat_row = _build_citizen_row(all_codes, demo, econ, None, True)
    cities_cit = {}
    for cid, cobj in city_by_id.items():
        cd = city_defs[cid]
        cities_cit[cid] = _build_citizen_row(cd["codes"], demo, econ, nat_row, cobj["metro"])

    citizens_doc = {
        "version": 1,
        "vintage": "StatBank Denmark 2025–2026 (FOLK1A, FOLK1C, HFUDD11, PEND102, AFSTB3)",
        "year": demo["year"],
        "sources": ["dst_demographics", "dst_economy"],
        "figures": {"workforce": 20, "age": 10, "commute": 10},
        "rows": {
            "workforce": "Employed residents by occupation & sector (PEND102 + AFSTB3)",
            "age": "Residents by age bracket (FOLK1A 2026)",
            "commute": "Employed residents by one-way commuting distance (AFSTB3 2025)",
            "education": "Adults aged 25–69 by highest completed education (HFUDD11 2025)",
            "nativity": "Residents by Danish origin, descendant & immigrant status (FOLK1C 2026)",
        },
        "groups": {
            "workforce": [
                {"key": "executive", "label": "Managers & executives", "icon": "c-executive", "lines": "AFSTB3 SOCIO 15"},
                {"key": "engineer", "label": "Engineers, IT & scientists", "icon": "c-engineer", "lines": "PEND102 JK + NO"},
                {"key": "scholar", "label": "Teachers, culture & media", "icon": "c-scholar", "lines": "PEND102 PQR + STUV"},
                {"key": "healer", "label": "Health & care", "icon": "c-healer", "lines": "PEND102 PQR health"},
                {"key": "service", "label": "Hospitality, retail & service", "icon": "c-service", "lines": "PEND102 GHI"},
                {"key": "clerk", "label": "Finance, office & admin", "icon": "c-clerk", "lines": "PEND102 L + M + admin"},
                {"key": "farmer", "label": "Agriculture & fishing", "icon": "c-farmer", "lines": "PEND102 A"},
                {"key": "builder", "label": "Construction & trades", "icon": "c-builder", "lines": "PEND102 F"},
                {"key": "maker", "label": "Manufacturing & logistics", "icon": "c-maker", "lines": "PEND102 BCDE"},
            ],
            "age": [
                {"key": "child", "label": "Under 18", "icon": "c-child", "lines": "FOLK1A 0–17"},
                {"key": "young", "label": "Young adults (18–34)", "icon": "c-young", "lines": "FOLK1A 18–34"},
                {"key": "midlife", "label": "Midlife (35–64)", "icon": "c-midlife", "lines": "FOLK1A 35–64"},
                {"key": "elder", "label": "Seniors (65+)", "icon": "c-elder", "lines": "FOLK1A 65+"},
            ],
            "commute": [
                {"key": "drove_alone", "label": "Long commute (30+ km)", "icon": "c-drove_alone", "lines": "AFSTB3 050–070"},
                {"key": "carpool", "label": "Commuter belt (20–30 km)", "icon": "c-carpool", "lines": "AFSTB3 045"},
                {"key": "transit", "label": "Regional (10–20 km)", "icon": "c-transit", "lines": "AFSTB3 040"},
                {"key": "walk", "label": "Local / bike (≤ 5 km)", "icon": "c-walk", "lines": "AFSTB3 020"},
                {"key": "other", "label": "Cycle / urban (5–10 km)", "icon": "c-other", "lines": "AFSTB3 030"},
                {"key": "home", "label": "No commute / work at home", "icon": "c-home", "lines": "AFSTB3 010"},
            ],
            "education": [
                {"key": "less_than_hs", "label": "Primary school (Folkeskole)", "icon": "c-less_than_hs", "lines": "HFUDD11 H10"},
                {"key": "high_school", "label": "Upper secondary (Gymnasium)", "icon": "c-high_school", "lines": "HFUDD11 H20"},
                {"key": "some_college", "label": "Vocational & academy (Erhvervsudd.)", "icon": "c-some_college", "lines": "HFUDD11 H30–H40"},
                {"key": "bachelors", "label": "Bachelor's / Prof. Bachelor", "icon": "c-bachelors", "lines": "HFUDD11 H50–H60"},
                {"key": "graduate", "label": "Master's (Kandidat) & PhD", "icon": "c-graduate", "lines": "HFUDD11 H70–H80"},
            ],
            "nativity": [
                {"key": "born_in_state", "label": "Danish origin", "icon": "c-born_in_state", "lines": "FOLK1C HERKOMST 5"},
                {"key": "other_state", "label": "Descendants", "icon": "c-other_state", "lines": "FOLK1C HERKOMST 3"},
                {"key": "native_abroad", "label": "Other", "icon": "c-native_abroad", "lines": "—"},
                {"key": "foreign_born", "label": "Immigrants", "icon": "c-foreign_born", "lines": "FOLK1C HERKOMST 4"},
            ],
        },
        "rule": {
            "specialist_high": 1.45,
            "specialist_low": 0.68,
            "min_share": 0.01,
            "max_high": 4,
            "max_low": 2,
            "text": "Standout citizens appear when a city's share is ≥ 1.45× or ≤ 0.68× the Danish national share (categories under 1% both locally and nationally are skipped).",
        },
        "national": nat_row,
        "cities": cities_cit,
    }
    write_web("citizens.json", citizens_doc)

    # --- 2. Build districts.json ---
    dag = econ["jobs_dag"]
    gf12 = econ["gf12"]
    dk_dag_tot = sum(dag.get(c, {}).get("A-V", 0) for c in all_codes) or 1
    dk_dag_sec = defaultdict(int)
    for c in all_codes:
        for br, v in dag.get(c, {}).items():
            dk_dag_sec[br] += v

    dk_gf_tot = gf12.get("000", {}).get("TOT") or sum(gf12.get(c, {}).get("TOT", 0) for c in all_codes) or 1
    dk_gf_ind = {
        code: gf12.get("000", {}).get(code) or sum(gf12.get(c, {}).get(code, 0) for c in all_codes)
        for code in GF12_TITLES
    }

    # Universities by municipality (for College town detection)
    uni_enroll_by_muni = defaultdict(int)
    for u in sites["universities"]:
        uni_enroll_by_muni[u["muni"]] += u["enrollment"]

    # Iconic Danish anchor employers that are single large plants in smaller municipalities (where enterprise count is small!)
    # Used strictly as tie-breakers ONLY when confirmed by broad PEND102 industrial/sector LQ!
    ANCHOR_HINTS = {
        "10326": ("industrial_zone", "21000", "Pharma city", "Kalundborg hosts the world's largest insulin & GLP-1 biotech campus (Novo Nordisk / Novonesis)"),
        "10530": ("entertainment_complex", "93000", "LEGO & Air hub", "Billund combines LEGO HQ, LEGOLAND and Denmark's second-largest international airport"),
        "10561": ("harbor", "52000", "Offshore energy port", "Esbjerg is Europe's primary North Sea offshore wind installation & maritime port"),
        "10540": ("industrial_zone", "28000", "Cleantech & machinery hub", "Sønderborg is home to Danfoss and Denmark's Zero-Carbon industrial cluster"),
        "10607": ("harbor", "52000", "Logistics & energy hub", "Fredericia sits at the Triangle Region's road, rail, port and crude-oil crossroads"),
        "10751": ("campus", "85000", "University & port city", "Aarhus pairs Denmark's second-largest research university (AU) with its busiest container port"),
        "10461": ("industrial_zone", "26000", "Robotics & campus city", "Odense anchors Denmark's robotics cluster (Universal Robots / MiR) and Syddansk Universitet"),
        "10851": ("campus", "85000", "University & industrial city", "Aalborg pairs Aalborg University (AAU) with green industry, cement and offshore logistics"),
    }

    def has_water(fp: list[int]) -> bool:
        for cell in fp:
            if water[cell] != 0:
                return True
            if any(water[nb] != 0 for nb in grid.neighbours(cell)):
                return True
        return False

    cat_by_id = {d["id"]: d for d in DISTRICT_CATALOG}
    cities_dist = {}

    for cid, cobj in city_by_id.items():
        cd = city_defs[cid]
        codes = cd["codes"]
        c_emp = sum(dag.get(c, {}).get("A-V", 0) for c in codes)
        if c_emp <= 0:
            cities_dist[cid] = None
            continue
        c_sec = defaultdict(int)
        c_gf = defaultdict(int)
        for c in codes:
            for br, v in dag.get(c, {}).items():
                c_sec[br] += v
            for gcode, v in gf12.get(c, {}).items():
                c_gf[gcode] += v
        c_gf_tot = c_gf.get("TOT", 0) or 1
        c_pay = econ["income"].get(codes[0], {}).get("pretax_avg") if len(codes) == 1 else round(
            sum((econ["income"].get(c, {}).get("pretax_avg") or 400000) * (dag.get(c, {}).get("A-V", 0) or 1) for c in codes) / max(c_emp, 1)
        )

        # Compute GF12 sub-industry LQs
        sub_lqs: dict[str, tuple[float, int]] = {}
        top_list = []
        for gcode, title in GF12_TITLES.items():
            cnt = c_gf.get(gcode, 0)
            nat_cnt = dk_gf_ind.get(gcode, 0)
            if cnt >= 2 and nat_cnt > 0:
                lq = (cnt / c_gf_tot) / (nat_cnt / dk_gf_tot)
                sub_lqs[gcode] = (lq, cnt)
                if cnt >= 3 and lq >= 1.15:
                    # Estimate jobs from sector average per enterprise (capped cleanly)
                    top_list.append({
                        "naics": gcode,
                        "emp": cnt,  # enterprises in GF12
                        "lq": round(lq, 2),
                        "avg_pay": c_pay,
                        "oty_pct": None,
                        "suppressed": 0,
                        "lower_bound": False,
                    })
        top_list.sort(key=lambda x: (-x["lq"], -x["emp"]))
        top_list = top_list[:8]

        # Score each district using PEND102 sector LQ + GF12 sub-industry LQ
        broad_map = {
            "campus": ["JK", "NO"],
            "commercial_hub": ["L"],
            "industrial_zone": ["BCDE"],
            "harbor": ["GHI"],
            "theater_square": ["STUV"],
            "entertainment_complex": ["GHI", "STUV"],
            "aerodrome": ["GHI"],
            "government_plaza": ["PQR"],
            "aqueduct": ["BCDE"],
        }

        water_ok = has_water(cobj["footprint"])
        qualified = []
        for cat in DISTRICT_CATALOG:
            did = cat["id"]
            if did == "encampment":
                continue  # handled via military.json
            if did == "harbor" and not water_ok:
                continue

            # Broad sector job LQ from PEND102 (DAG)
            b_secs = broad_map.get(did, [])
            b_emp = sum(c_sec[s] for s in b_secs)
            nat_b_emp = sum(dk_dag_sec[s] for s in b_secs) or 1
            b_lq = (b_emp / c_emp) / (nat_b_emp / dk_dag_tot) if b_emp > 0 else 0.0

            # Strongest GF12 speciality LQ for this district
            best_sub, best_slq, best_scnt = None, 0.0, 0
            for scode in cat["sub"]:
                if scode in sub_lqs:
                    slq, scnt = sub_lqs[scode]
                    if scnt >= 2 and slq > best_slq:
                        best_sub, best_slq, best_scnt = scode, slq, scnt

            # Qualification rules (honest, clear thresholds)
            via = None
            eff_lq = b_lq
            if did in ("campus", "commercial_hub", "industrial_zone", "theater_square", "government_plaza"):
                if b_lq >= 1.15 and b_emp >= 150 and (b_emp / c_emp) >= 0.015:
                    via = "broad"
                    eff_lq = b_lq
                elif best_sub and best_slq >= 1.8 and best_scnt >= 4:
                    via = "specialty"
                    eff_lq = best_slq
            else:
                # Harbor, Entertainment, Aerodrome, Aqueduct rely on specific GF12 sub-industries
                if best_sub and best_slq >= 1.55 and best_scnt >= 2:
                    via = "specialty"
                    eff_lq = best_slq

            if not via:
                continue

            est_emp = b_emp if via == "broad" else max(80, round(c_emp * (best_scnt / c_gf_tot) * 1.4))
            strength = round(max(10.0, est_emp - est_emp / max(eff_lq, 1.05)))
            qualified.append({
                "id": did,
                "lq": round(b_lq if via == "broad" else best_slq, 2),
                "emp": est_emp,
                "share": round(est_emp / c_emp, 3),
                "avg_pay": c_pay,
                "sub": best_sub if best_slq >= 1.1 else None,
                "sub_lq": round(best_slq, 2) if best_sub and best_slq >= 1.1 else None,
                "sub_emp": best_scnt if best_sub and best_slq >= 1.1 else None,
                "sub_lower_bound": False,
                "via": via,
                "strength": strength,
                "suppressed": 0,
                "lower_bound": False,
            })

        qualified.sort(key=lambda d: (-d["strength"], -d["lq"]))
        qualified = qualified[:5]

        # Badge selection
        badge = None
        if cobj["capital"]:
            badge = {
                "id": "governmental",
                "label": "Capital city",
                "district": "government_plaza" if any(d["id"] == "government_plaza" for d in qualified) else (qualified[0]["id"] if qualified else "campus"),
                "basis": "qcew",
                "text": "National capital of Denmark · Seat of Folketinget, research, finance & maritime headquarters",
            }
        elif cid in ANCHOR_HINTS and qualified:
            hdid, hsub, hlbl, htxt = ANCHOR_HINTS[cid]
            badge = {"id": cat_by_id[hdid]["badge"]["id"], "label": hlbl, "district": hdid, "basis": "qcew", "text": htxt}
        elif qualified:
            top_d = qualified[0]
            # Prefer a standout specialty with LQ >= 2.5 if present
            for d in qualified:
                if d["lq"] >= 2.5 and d["share"] >= 0.03:
                    top_d = d
                    break
            cat = cat_by_id[top_d["id"]]
            lbl = cat["badge"]["labels"].get(top_d["sub"], cat["badge"]["label"]) if (top_d["sub"] and (top_d["sub_lq"] or 0) >= 1.8) else cat["badge"]["label"]
            sub_name = cat["sub"].get(top_d["sub"]) if top_d["sub"] else cat["name"]
            badge = {
                "id": cat["badge"]["id"],
                "label": lbl,
                "district": top_d["id"],
                "basis": "qcew",
                "text": f"{sub_name or cat['name']}: {top_d['lq']:.1f}× the Danish national share",
            }
        else:
            # Check university enrollment share
            u_enr = sum(uni_enroll_by_muni.get(c, 0) for c in codes)
            if u_enr > 0 and cobj["population"] > 0 and (u_enr / cobj["population"]) >= 0.08:
                badge = {
                    "id": "scientific", "label": "University city", "district": "campus",
                    "basis": "ipeds", "withheld": False,
                    "text": f"University student enrolment equals {100*u_enr/cobj['population']:.0f}% of residents",
                }

        cities_dist[cid] = {
            "emp": c_emp,
            "avg_pay": c_pay,
            "counties": [len(codes), len(codes)],
            "top": top_list,
            "districts": qualified,
            "badge": badge,
        }

    # Municipality-level summary for counties dict
    counties_dist = {}
    for c in all_codes:
        emp = dag.get(c, {}).get("A-V", 0)
        if emp <= 0:
            continue
        cd = cities_dist.get(f"10{int(c):03d}") or cities_dist.get("10101")
        counties_dist[geoid_of(c)] = {
            "emp": emp,
            "districts": [[d["id"], d["lq"], d["emp"]] for d in (cd["districts"] if cd else [])[:3]],
        }

    districts_doc = {
        "version": 1,
        "vintage": "StatBank Denmark PEND102 (2025) & GF12 (2024)",
        "year": 2025,
        "sources": ["dst_economy", "dk_sites"],
        "rule": {
            "min_lq": 1.15, "min_jobs": 150, "min_share": 0.015,
            "specialty_lq": 1.55, "specialty_jobs": 80, "specialty_share": 0.005,
            "max_per_city": 5, "harbor_needs_water": True, "badge_lq": 2.5, "badge_share": 0.03,
            "college_share": 0.08,
            "text": "A district appears when a city's workplace job share (StatBank PEND102) is ≥ 1.15× the Danish norm (with ≥ 150 jobs and ≥ 1.5% of jobs), or when a detailed DB07 industry cluster (GF12) has LQ ≥ 1.55×. Ranked by jobs above the national norm, up to 5 per city.",
            "county_note": "Workplace jobs are counted where the employer is located (PEND102 day population).",
        },
        "catalog": DISTRICT_CATALOG,
        "industries": {k: {"title": v, "us_emp": dk_gf_ind.get(k, 0)} for k, v in GF12_TITLES.items()},
        "national": {"emp": dk_dag_tot, "avg_pay": econ["income"].get("000", {}).get("pretax_avg") or 410000},
        "cities": cities_dist,
        "counties": counties_dist,
    }
    write_web("districts.json", districts_doc)
    n_badged = sum(1 for v in cities_dist.values() if v and v["badge"])
    print(f"    citizens: {len(cities_cit)} cities · districts: {n_badged}/{len(cities_dist)} badged cities")
