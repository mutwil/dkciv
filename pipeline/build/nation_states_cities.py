"""Build nation.json, states.json (11 Danish Provinces / Landsdele), cities.json (82 Danish cities),
and resources.json (Danish offshore/onshore wind, solar, biomass CHP, geothermal, oil/gas & quarries).
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from ..core.dk_meta import (
    MUNICIPALITIES,
    PROVINCES,
    PROVINCE_BY_ABBR,
    PROVINCE_BY_FIPS,
    build_city_definitions,
    city_id_of,
    geoid_of,
)
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web

REQUIRES = ["_world", "dst_demographics", "dst_economy", "energidata"]
PRODUCES = ["nation.json", "states.json", "cities.json", "resources.json"]

# Civilization-style Yields translated to real StatBank Denmark metrics
YIELDS = [
    {
        "key": "food", "icon": "y-food", "emoji": "🌾", "label": "Food", "color": "#7fbf3f", "unit": "workers",
        "description": "Employed residents working in agriculture, forestry and fishing (StatBank PEND102 sector A).",
    },
    {
        "key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Production", "color": "#d97a29", "unit": "workers",
        "description": "Employed residents working in manufacturing, utilities, mining and construction (PEND102 sectors B–F).",
    },
    {
        "key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Gold", "color": "#e5bf46", "unit": "usd",
        "description": "Gross Domestic Product in current DKK (StatBank NRHP by Province, apportioned to cities by workplace jobs & wages).",
    },
    {
        "key": "science", "icon": "y-science", "emoji": "🔬", "label": "Science", "color": "#4ba3e3", "unit": "workers",
        "description": "Employed residents working in IT, media, scientific R&D, engineering and business services (PEND102 sectors J–K & M–O).",
    },
    {
        "key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Culture", "color": "#b472e0", "unit": "workers",
        "description": "Employed residents working in arts, entertainment, culture, sports and recreation (PEND102 sectors S–V).",
    },
]

# Unified industry keys shared by jobs (PEND102 DB25) and gdp_by_industry (NRBP10)
INDUSTRIES = {
    "agriculture": "Agriculture, forestry & fishing",
    "manufacturing": "Manufacturing, energy & utilities",
    "construction": "Construction & civil engineering",
    "trade_transport": "Trade, transport & hospitality",
    "information": "IT, telecom & media",
    "finance": "Finance & insurance",
    "real_estate": "Real estate & housing",
    "professional": "Science, consulting & business services",
    "public_services": "Public admin, education & health",
    "arts": "Culture, leisure & other services",
}

PEND_TO_IND = {
    "A": "agriculture",
    "BCDE": "manufacturing",
    "F": "construction",
    "GHI": "trade_transport",
    "JK": "information",
    "L": "finance",
    "M": "real_estate",
    "NO": "professional",
    "PQR": "public_services",
    "STUV": "arts",
}

NRBP_TO_IND = {
    "VA": "agriculture",
    "VB": "manufacturing",
    "VC": "manufacturing",
    "VD_E": "manufacturing",
    "VF": "construction",
    "VG_I": "trade_transport",
    "VJ": "information",
    "VK": "finance",
    "VLA": "real_estate",
    "VLB": "real_estate",
    "VM_N": "professional",
    "VO_Q": "public_services",
    "VR_S": "arts",
}

RESOURCE_TYPES = [
    {"id": "offshore_wind", "name": "Offshore wind park", "category": "energy", "emoji": "🌬️", "icon": "r-wind", "color": "#5cc8e8", "unit": "MW", "source": "energidata", "description": "Major Danish offshore wind farms in the North Sea, Kattegat, Øresund & Baltic Sea (≥ 20 MW)."},
    {"id": "wind", "name": "Onshore wind cluster", "category": "energy", "emoji": "💨", "icon": "r-wind", "color": "#7fd4a8", "unit": "MW", "source": "energidata", "description": "Municipal onshore wind turbine capacity ≥ 60 MW (Energi Data Service live register)."},
    {"id": "solar", "name": "Solar park cluster", "category": "energy", "emoji": "☀️", "icon": "r-solar", "color": "#f2cb4c", "unit": "MW", "source": "energidata", "description": "Municipal utility-scale & rooftop solar PV capacity ≥ 60 MW (Energi Data Service)."},
    {"id": "biomass_chp", "name": "Biomass & CHP plant", "category": "energy", "emoji": "⚡", "icon": "r-gas_plant", "color": "#8ac957", "unit": "MW", "source": "energidata", "description": "Central combined heat & power (CHP) stations running primarily on wood pellets, wood chips & waste (≥ 50 MW)."},
    {"id": "gas_plant", "name": "Reserve thermal plant", "category": "energy", "emoji": "🔥", "icon": "r-gas_plant", "color": "#e88b45", "unit": "MW", "source": "energidata", "description": "Peak-load thermal reserve power station (Energinet)."},
    {"id": "coal_plant", "name": "CHP thermal station", "category": "energy", "emoji": "🏭", "icon": "r-coal_plant", "color": "#a88368", "unit": "MW", "source": "energidata", "description": "Nordjyllandsværket combined heat & power station."},
    {"id": "geothermal", "name": "Geothermal heating", "category": "energy", "emoji": "♨️", "icon": "r-geothermal", "color": "#e06753", "unit": "MW", "source": "energidata", "description": "Deep geothermal district heating facilities (Aarhus, Sønderborg, Thisted)."},
    {"id": "oil", "name": "Oil refinery & terminal", "category": "mineral", "emoji": "🛢️", "icon": "r-oil", "color": "#8c7258", "unit": "kt/yr", "source": "energidata", "description": "Danish crude oil refineries and North Sea pipeline terminals (Kalundborg, Fredericia)."},
    {"id": "gas", "name": "Natural gas terminal & storage", "category": "mineral", "emoji": "⛽", "icon": "r-gas", "color": "#d69a5c", "unit": "Mm³", "source": "energidata", "description": "North Sea / Baltic Pipe gas landing terminal (Nybro) and underground salt-cavern / aquifer storage."},
    {"id": "mineral_chalk", "name": "Chalk & limestone quarry", "category": "mineral", "emoji": "⛏️", "icon": "r-iron", "color": "#d9d4c5", "unit": "tons/yr", "source": "energidata", "description": "Major Danish Cretaceous chalk and Danian coral limestone quarries (Aalborg Portland, Faxe)."},
    {"id": "mineral_salt", "name": "Salt diapir plant", "category": "mineral", "emoji": "🧂", "icon": "r-silver", "color": "#e6edf2", "unit": "tons/yr", "source": "energidata", "description": "Hvornum salt dome solution mining (Dansk Salt, Mariager)."},
    {"id": "mineral_clay", "name": "Moler (diatomite) quarry", "category": "mineral", "emoji": "🪨", "icon": "r-copper", "color": "#c9a679", "unit": "tons/yr", "source": "energidata", "description": "Unique Eocene moler diatomite quarries on Fur and Mors (Limfjorden)."},
    {"id": "mineral_granite", "name": "Baltic granite quarry", "category": "mineral", "emoji": "💎", "icon": "r-iron", "color": "#b08e88", "unit": "tons/yr", "source": "energidata", "description": "Precambrian granite quarries on Bornholm."},
]


def nearest_land(grid: HexGrid, owner: list[int], x: float, y: float, prefer_owner: int | None = None) -> int:
    c = grid.cell_at(x, y)
    if 0 <= c < grid.size and owner[c] >= 0 and (prefer_owner is None or owner[c] == prefer_owner):
        return c
    best, best_d = -1, float("inf")
    for i in range(grid.size):
        if owner[i] < 0:
            continue
        if prefer_owner is not None and owner[i] != prefer_owner:
            continue
        col, row = grid.col_row(i)
        cx, cy = grid.center(col, row)
        d = math.hypot(cx - x, cy - y)
        if d < best_d:
            best_d, best = d, i
    if best >= 0:
        return best
    return nearest_land(grid, owner, x, y, None) if prefer_owner is not None else 0


def _jobs_dict(raw_by_code: dict[str, dict[str, int]], codes: list[str]) -> dict[str, int]:
    out = {k: 0 for k in INDUSTRIES}
    for c in codes:
        for br, ind in PEND_TO_IND.items():
            out[ind] += raw_by_code.get(c, {}).get(br, 0)
    return out


def _yields_from(jobs: dict[str, int], gdp: float | None) -> dict[str, float | None]:
    return {
        "food": jobs.get("agriculture", 0),
        "production": jobs.get("manufacturing", 0) + jobs.get("construction", 0),
        "gold": round(gdp) if gdp is not None else None,
        "science": jobs.get("information", 0) + jobs.get("professional", 0),
        "culture": jobs.get("arts", 0),
    }


def _weighted_avg(pairs: list[tuple[float | None, float]]) -> float | None:
    num = sum(v * w for v, w in pairs if v is not None and w > 0)
    den = sum(w for v, w in pairs if v is not None and w > 0)
    return num / den if den > 0 else None


def _rank_list(values: list[tuple[int, float | None, float]]) -> dict[int, int | None]:
    """values = [(idx, val, tie_pop)]. Returns idx -> 1-based rank (1=highest) or None."""
    valid = [(i, v, tp) for i, v, tp in values if v is not None]
    valid.sort(key=lambda x: (-x[1], -x[2], x[0]))
    out: dict[int, int | None] = {i: None for i, _, _ in values}
    for rk, (i, _, _) in enumerate(valid, 1):
        out[i] = rk
    return out


def build() -> None:
    w = load_interim("_world")
    demo = load_interim("dst_demographics")
    econ = load_interim("dst_economy")
    en = load_interim("energidata")

    grid = HexGrid(**w["grid"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]
    county_arr = w["county"]
    samples = w["county_samples"]
    muni_codes = w["muni_codes"]
    muni_idx_by_code = {c: i for i, c in enumerate(muni_codes)}
    prov_idx_by_fips = {f: i for i, f in enumerate(w["states"])}

    pop_s = demo["pop_series"]
    year = demo["year"]  # 2026
    growth_years = [2021, year]
    gdp_year = econ["gdp_year"]

    # Helper to compute population & growth for a set of municipality codes
    def agg_pop_series(codes: list[str]) -> dict[str, int]:
        yrs = sorted({y for c in codes for y in pop_s.get(c, {})})
        return {y: sum(pop_s.get(c, {}).get(y, 0) for c in codes) for y in yrs}

    def calc_growth(series: dict[str, int]) -> float | None:
        p0, p1 = series.get(str(growth_years[0])), series.get(str(growth_years[1]))
        if not p0 or not p1 or p0 <= 0:
            return None
        g = p1 / p0 - 1.0
        return round(g, 4) if abs(g) <= 0.25 else None

    # --- 1. Build resources.json FIRST so states.json can summarize mapped MW accurately ---
    res_items = []
    # 1a. Major curated sites (offshore wind parks, CHP power stations, geothermal, refineries, gas, quarries)
    for s in en["major_sites"]:
        x, y = proj(s["lon"], s["lat"])
        mcode = s["muni"]
        pfips = MUNICIPALITIES[mcode][0]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        c_raw = grid.cell_at(x, y)
        # Offshore wind parks stay on their true water hex if inside map; onshore sites snap to land
        if s["type"] == "offshore_wind" and 0 <= c_raw < grid.size:
            cell = c_raw
        else:
            cell = nearest_land(grid, owner, x, y, prov_idx_by_fips[pfips])
        res_items.append(
            {
                "type": s["type"],
                "name": s["name"],
                "x": round(x, 1),
                "y": round(y, 1),
                "cell": cell,
                "value": s["value"],
                "detail": s["detail"],
                "state": abbr,
                "cbsa": city_id_of(mcode),
            }
        )

    # 1b. Live municipal onshore wind (>= 60 MW) and solar (>= 60 MW) clusters from Energi Data Service!
    for code, mdata in sorted(en["by_municipality"].items()):
        pfips, mname, town, lon, lat = MUNICIPALITIES[code]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        # Pick representative non-city-centre land cell in the municipality
        m_idx = muni_idx_by_code.get(code)
        m_cells = [i for i, c in enumerate(county_arr) if c == m_idx and owner[i] >= 0]
        if mdata["onshore_wind_mw"] >= 60:
            cell = m_cells[len(m_cells) // 3] if m_cells else nearest_land(grid, owner, *proj(lon, lat))
            col, row = grid.col_row(cell)
            cx, cy = grid.center(col, row)
            res_items.append(
                {
                    "type": "wind",
                    "name": f"{mname} Onshore Wind",
                    "x": round(cx, 1),
                    "y": round(cy, 1),
                    "cell": cell,
                    "value": round(mdata["onshore_wind_mw"]),
                    "detail": f"{mdata['n_onshore_turbines']} turbines · Energi Data Service ({en['month']})",
                    "state": abbr,
                    "cbsa": city_id_of(code),
                }
            )
        if mdata["solar_mw"] >= 60:
            cell = m_cells[(2 * len(m_cells)) // 3] if m_cells else nearest_land(grid, owner, *proj(lon, lat))
            col, row = grid.col_row(cell)
            cx, cy = grid.center(col, row)
            res_items.append(
                {
                    "type": "solar",
                    "name": f"{mname} Solar Parks",
                    "x": round(cx, 1),
                    "y": round(cy, 1),
                    "cell": cell,
                    "value": round(mdata["solar_mw"]),
                    "detail": f"{mdata['n_solar_units']:,} PV installations · Energi Data Service ({en['month']})",
                    "state": abbr,
                    "cbsa": city_id_of(code),
                }
            )

    type_by_id = {t["id"]: t for t in RESOURCE_TYPES}
    nat_res: dict[str, dict] = {t["id"]: {"count": 0, "value": 0, "unit": t["unit"]} for t in RESOURCE_TYPES}
    st_res: dict[str, dict[str, dict]] = defaultdict(dict)
    for it in res_items:
        tid = it["type"]
        val = it["value"] or 0
        nat_res[tid]["count"] += 1
        nat_res[tid]["value"] += val
        st = it["state"]
        if tid not in st_res[st]:
            st_res[st][tid] = {"count": 0, "value": 0, "unit": type_by_id[tid]["unit"]}
        st_res[st][tid]["count"] += 1
        st_res[st][tid]["value"] += val

    resources_doc = {
        "types": RESOURCE_TYPES,
        "items": res_items,
        "summary": {
            "note": "Totals of mapped sites above each type's threshold (offshore wind ≥20 MW, municipal onshore wind & solar ≥60 MW, CHP ≥50 MW). Smaller distributed turbines and rooftop panels are omitted from map markers.",
            "national": nat_res,
            "states": dict(st_res),
        },
    }
    write_web("resources.json", resources_doc)

    # --- 2. Apportion Province NRHP GDP & NRBP10 GVA to municipalities cleanly using workplace jobs & wages ---
    # Each province's exact StatBank NRHP GDP is preserved to the exact krone when summed over its municipalities!
    muni_gdp: dict[str, float] = {}
    muni_gdp_ind: dict[str, dict[str, float]] = {}

    for p in PROVINCES:
        pfips = p["fips"]
        pcodes = [c for c, meta in MUNICIPALITIES.items() if meta[0] == pfips]
        prov_gdp = econ["gdp_by_prov"].get(pfips)
        prov_gva_raw = econ["gva_by_prov"].get(pfips, {})
        prov_gva_ind: dict[str, float] = defaultdict(float)
        for br, ind in NRBP_TO_IND.items():
            if br in prov_gva_raw:
                prov_gva_ind[ind] += prov_gva_raw[br]

        # Weight each municipality within its province by workplace jobs × relative income factor
        weights = {}
        for c in pcodes:
            dag_tot = econ["jobs_dag"].get(c, {}).get("A-V") or econ["jobs_nat"].get(c, {}).get("A-V") or 1
            inc = econ["income"].get(c, {}).get("pretax_avg") or 400000
            weights[c] = dag_tot * (inc / 400000.0) ** 0.35
        w_sum = sum(weights.values()) or 1.0

        # Per-industry apportionment using workplace sector jobs in PEND102
        ind_job_sum = {ind: 0.0 for ind in INDUSTRIES}
        muni_dag_jobs = {}
        for c in pcodes:
            mj = _jobs_dict(econ["jobs_dag"], [c])
            muni_dag_jobs[c] = mj
            for ind in INDUSTRIES:
                ind_job_sum[ind] += mj[ind]

        for c in pcodes:
            if prov_gdp is not None:
                muni_gdp[c] = prov_gdp * (weights[c] / w_sum)
            muni_gdp_ind[c] = {}
            for ind in INDUSTRIES:
                gva_tot = prov_gva_ind.get(ind, 0.0)
                if ind_job_sum[ind] > 0:
                    muni_gdp_ind[c][ind] = gva_tot * (muni_dag_jobs[c][ind] / ind_job_sum[ind])
                else:
                    muni_gdp_ind[c][ind] = gva_tot * (weights[c] / w_sum)

    # --- 3. Build nation.json ---
    all_codes = sorted(MUNICIPALITIES)
    dk_series = pop_s.get("000") or agg_pop_series(all_codes)
    dk_pop = dk_series.get(str(year)) or sum(pop_s.get(c, {}).get(str(year), 0) for c in all_codes)
    dk_jobs = _jobs_dict(econ["jobs_nat"], all_codes)
    dk_emp = sum(econ["jobs_nat"].get(c, {}).get("A-V", 0) for c in all_codes)
    dk_gdp = econ["gdp_by_prov"].get("000") or sum(econ["gdp_by_prov"].get(p["fips"], 0) for p in PROVINCES)
    dk_gva_ind: dict[str, int] = defaultdict(int)
    for br, ind in NRBP_TO_IND.items():
        if br in econ["gva_by_prov"].get("000", {}):
            dk_gva_ind[ind] += int(round(econ["gva_by_prov"]["000"][br]))

    nation_obj = {
        "population": dk_pop,
        "employed": dk_emp,
        "yields": _yields_from(dk_jobs, dk_gdp),
        "jobs": dk_jobs,
        "median_income": econ["income"].get("000", {}).get("disposable_avg"),
        "median_rent": None,
        "home_value": econ["home_value"].get("000", {}).get("residential_avg"),
        "unemployment": econ["unemployment"].get("000"),
        "rent_burden": None,
        "gdp": dk_gdp,
        "gdp_year": gdp_year,
        "gdp_by_industry": dict(dk_gva_ind),
        "growth": calc_growth(dk_series),
        "growth_years": growth_years,
    }

    nation_doc = {
        "vintage": f"StatBank Denmark {year} (FOLK1A, PEND102, INDKP101, EJDFOE1, AULP01)",
        "year": year,
        "gdp_vintage": f"StatBank Denmark NRHP / NRBP10 ({gdp_year})",
        "nation": nation_obj,
        "yields": YIELDS,
        "industries": INDUSTRIES,
    }
    write_web("nation.json", nation_doc)

    # --- 4. Build states.json (11 Danish Provinces / Landsdele) ---
    mw_type_ids = [t["id"] for t in RESOURCE_TYPES if t["unit"] == "MW"]
    pct_keys = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
    states_list = []

    for s_idx, p in enumerate(PROVINCES):
        pfips, abbr, pname = p["fips"], p["abbr"], p["name"]
        pcodes = [c for c, meta in MUNICIPALITIES.items() if meta[0] == pfips]
        p_series = agg_pop_series(pcodes)
        p_pop = p_series.get(str(year), 0)
        p_jobs = _jobs_dict(econ["jobs_nat"], pcodes)
        p_emp = sum(econ["jobs_nat"].get(c, {}).get("A-V", 0) for c in pcodes)
        p_gdp = econ["gdp_by_prov"].get(pfips)
        p_gva_ind: dict[str, int] = defaultdict(int)
        for br, ind in NRBP_TO_IND.items():
            if br in econ["gva_by_prov"].get(pfips, {}):
                p_gva_ind[ind] += int(round(econ["gva_by_prov"][pfips][br]))

        p_inc = econ["income"].get(pfips, {}).get("disposable_avg") or _weighted_avg(
            [(econ["income"].get(c, {}).get("disposable_avg"), pop_s.get(c, {}).get(str(year), 0)) for c in pcodes]
        )
        p_hv = _weighted_avg(
            [(econ["home_value"].get(c, {}).get("residential_avg"), pop_s.get(c, {}).get(str(year), 0)) for c in pcodes]
        )
        p_unemp = econ["unemployment"].get(pfips) or _weighted_avg(
            [(econ["unemployment"].get(c), pop_s.get(c, {}).get(str(year), 0)) for c in pcodes]
        )

        # Land cover mean over province hexes
        p_cells = [i for i, o in enumerate(owner) if o == s_idx and w["cover"][i] > 0]
        land = None
        if p_cells:
            land = {k: round(sum(w["pct"][k][i] for i in p_cells) / (100.0 * len(p_cells)), 4) for k in pct_keys}

        # Mapped energy summary
        by_type = {tid: round(st_res.get(abbr, {}).get(tid, {}).get("value", 0)) for tid in mw_type_ids}
        sites_c = {tid: int(st_res.get(abbr, {}).get(tid, {}).get("count", 0)) for tid in mw_type_ids}
        energy = {
            "unit": "MW",
            "total": sum(by_type.values()),
            "by_type": by_type,
            "sites": sites_c,
            "note": "Only the mapped sites in resources.json (offshore wind ≥20 MW, onshore wind/solar ≥60 MW, CHP ≥50 MW); not the province's total generating capacity.",
        }

        states_list.append(
            {
                "fips": pfips,
                "abbr": abbr,
                "name": pname,
                "population": p_pop,
                "employed": p_emp,
                "yields": _yields_from(p_jobs, p_gdp),
                "jobs": p_jobs,
                "median_income": round(p_inc) if p_inc is not None else None,
                "median_rent": None,
                "home_value": round(p_hv) if p_hv is not None else None,
                "unemployment": round(p_unemp, 4) if p_unemp is not None else None,
                "rent_burden": None,
                "gdp": p_gdp,
                "gdp_year": gdp_year,
                "gdp_by_industry": dict(p_gva_ind),
                "growth": calc_growth(p_series),
                "growth_years": growth_years,
                "ranks": {},
                "land": land,
                "energy": energy,
            }
        )

    # Province yield ranks (1..11)
    for yk in [y["key"] for y in YIELDS]:
        rks = _rank_list([(i, s["yields"][yk], s["population"]) for i, s in enumerate(states_list)])
        for i, rk in rks.items():
            states_list[i]["ranks"][yk] = rk

    write_web("states.json", states_list)

    # --- 5. Build cities.json (82 Danish cities / urban areas) ---
    city_defs = build_city_definitions()
    used_cells: set[int] = set()
    cities_list = []

    # Sort biggest first so major cities claim their exact central hex first
    def _cpop(cd):
        return sum(pop_s.get(c, {}).get(str(year), 0) for c in cd["codes"])

    city_defs.sort(key=lambda cd: (-_cpop(cd), cd["id"]))

    for cd in city_defs:
        codes = cd["codes"]
        c_series = agg_pop_series(codes)
        c_pop = c_series.get(str(year), 0)
        c_jobs = _jobs_dict(econ["jobs_nat"], codes)
        c_emp = sum(econ["jobs_nat"].get(c, {}).get("A-V", 0) for c in codes)
        c_gdp = round(sum(muni_gdp.get(c, 0.0) for c in codes))
        c_gdp_ind = {
            ind: round(sum(muni_gdp_ind.get(c, {}).get(ind, 0.0) for c in codes))
            for ind in INDUSTRIES
        }
        c_inc = _weighted_avg([(econ["income"].get(c, {}).get("disposable_avg"), pop_s.get(c, {}).get(str(year), 0)) for c in codes])
        c_hv = _weighted_avg([(econ["home_value"].get(c, {}).get("residential_avg"), pop_s.get(c, {}).get(str(year), 0)) for c in codes])
        c_unemp = _weighted_avg([(econ["unemployment"].get(c), pop_s.get(c, {}).get(str(year), 0)) for c in codes])

        x, y = proj(cd["lon"], cd["lat"])
        pref_prov = prov_idx_by_fips[PROVINCE_BY_ABBR[cd["states"][0]]["fips"]]
        cell = nearest_land(grid, owner, x, y, pref_prov)
        # Keep city cells distinct if possible
        if cell in used_cells:
            for nb in grid.neighbours(cell):
                if owner[nb] >= 0 and nb not in used_cells:
                    cell = nb
                    break
        used_cells.add(cell)

        # Footprint: Danish land hexes where >= 4 of 7 samples belong to member municipalities
        member_m_idxs = {muni_idx_by_code[c] for c in codes if c in muni_idx_by_code}
        fp = {cell}
        for i in range(grid.size):
            if owner[i] < 0:
                continue
            s_i = samples[i]
            if s_i and sum(1 for m in s_i if m in member_m_idxs) >= 4:
                fp.add(i)
            elif county_arr[i] in member_m_idxs:
                fp.add(i)

        cities_list.append(
            {
                "id": cd["id"],
                "name": cd["name"],
                "full": cd["full"],
                "states": cd["states"],
                "metro": c_pop >= 50000 or cd["capital"],
                "capital": cd["capital"],
                "x": round(x, 1),
                "y": round(y, 1),
                "cell": cell,
                "population": c_pop,
                "employed": c_emp,
                "yields": _yields_from(c_jobs, c_gdp),
                "jobs": c_jobs,
                "median_income": round(c_inc) if c_inc is not None else None,
                "median_rent": None,
                "home_value": round(c_hv) if c_hv is not None else None,
                "unemployment": round(c_unemp, 4) if c_unemp is not None else None,
                "rent_burden": None,
                "gdp": c_gdp,
                "gdp_year": gdp_year,
                "gdp_by_industry": c_gdp_ind,
                "gdp_estimated": list(INDUSTRIES.keys()) if len(codes) < len([c for c, m in MUNICIPALITIES.items() if m[0] == PROVINCE_BY_ABBR[cd["states"][0]]["fips"]]) else None,
                "growth": calc_growth(c_series),
                "growth_years": growth_years,
                "counties": sorted(geoid_of(c) for c in codes),
                "footprint": sorted(fp),
                "pop_series": c_series,
                "ranks": {},
                "peers": [],
            }
        )

    cities_list.sort(key=lambda c: (-c["population"], c["id"]))

    # Ranks & 5 nearest-population peers
    rank_keys = ["population", "gdp", "gdp_per_capita", "growth"] + [y["key"] for y in YIELDS]
    for k in rank_keys:
        vals = []
        for i, c in enumerate(cities_list):
            if k == "gdp_per_capita":
                v = c["gdp"] / c["population"] if c["gdp"] is not None and c["population"] else None
            elif k in ("population", "gdp", "growth"):
                v = c[k]
            else:
                v = c["yields"][k]
            vals.append((i, v, c["population"]))
        rks = _rank_list(vals)
        for i, rk in rks.items():
            cities_list[i]["ranks"][k] = rk

    for i, c in enumerate(cities_list):
        lp = math.log(max(c["population"], 1))
        others = sorted(
            (abs(math.log(max(o["population"], 1)) - lp), o["id"])
            for j, o in enumerate(cities_list)
            if j != i
        )
        c["peers"] = [oid for _, oid in others[:5]]

    write_web("cities.json", cities_list)
    print(
        f"    nation DK={dk_pop:,} (GDP {dk_gdp/1e12:.2f}T DKK) · "
        f"{len(states_list)} provinces · {len(cities_list)} cities · {len(res_items)} resource sites"
    )
