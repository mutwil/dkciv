"""Build science.json (OpenAlex Danish research output & PhD density) and
society.json (detailed Danish crime breakdown, 2015–2025 trends, pigs vs people,
computed fascinating facts & per-city local safety/society indicators).
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS, build_city_definitions, city_id_of, geoid_of
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from .nation_states_cities import nearest_land

REQUIRES = [
    "_world",
    "dst_demographics",
    "dst_economy",
    "dst_society",
    "openalex_dk",
    "energidata",
    "cities.json",
]
PRODUCES = ["science.json", "society.json"]

INST_TYPE_META = {
    "education": ("Universities & Colleges", "#4a86d6"),
    "healthcare": ("University Hospitals", "#d65a6e"),
    "company": ("Industry R&D Firms", "#e0b54c"),
    "facility": ("Research Institutes", "#3f9c82"),
    "government": ("Public Agencies", "#9a7bc9"),
    "nonprofit": ("Foundations & NGOs", "#d98a2b"),
    "archive": ("Museums & Archives", "#70a8b8"),
    "funder": ("Research Funders", "#8a9ab0"),
    "other": ("Other Institutions", "#8a8880"),
}

# Non-overlapping HDYR07 areas that partition 100% of Denmark cleanly
HDYR_AREAS = [
    ("15", "Hovedstaden & Nordsjælland", ["KBH", "OME", "NSJ"], ["01", "02", "03"]),
    ("04", "Bornholm", ["BOR"], ["04"]),
    ("085", "Region Sjælland", ["ØSJ", "VSJ"], ["05", "06"]),
    ("07", "Fyn", ["FYN"], ["07"]),
    ("08", "Sydjylland", ["SJY"], ["08"]),
    ("09", "Østjylland", ["ØJY"], ["09"]),
    ("10", "Vestjylland", ["VJY"], ["10"]),
    ("081", "Nordjylland", ["NJY"], ["11"]),
]


def _pct_chg(old: float, new: float) -> float | None:
    return round((new - old) / old, 4) if old else None


def build() -> None:
    w = load_interim("_world")
    demo = load_interim("dst_demographics")
    soc = load_interim("dst_society")
    sci = load_interim("openalex_dk")
    eds = load_interim("energidata")

    grid = HexGrid(**w["grid"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]
    year = demo["year"]
    dk_pop = demo["pop_series"].get("000", {}).get(str(year)) or sum(
        demo["pop_series"].get(c, {}).get(str(year)) or 0 for c in MUNICIPALITIES
    )

    def _muni_pt(code: str) -> tuple[float, float, int]:
        _, _, _, lon, lat = MUNICIPALITIES[code]
        x, y = proj(lon, lat)
        return round(x, 2), round(y, 2), nearest_land(grid, owner, x, y)

    # =========================================================================
    # 1. science.json (OpenAlex + HFUDD11 PhDs)
    # =========================================================================
    nat_sci = sci["national"]
    dk_edu = demo["education"].get("000", {})
    dk_phds = int(dk_edu.get("phd") or 0)
    dk_phd_1k = dk_edu.get("phd_per_1k")

    projected_insts = []
    type_agg: dict[str, dict] = defaultdict(lambda: {"count": 0, "works": 0, "citations": 0})
    for inst in sci["institutions"]:
        t = inst["type"] if inst["type"] in INST_TYPE_META else "other"
        type_agg[t]["count"] += 1
        type_agg[t]["works"] += inst["works"]
        type_agg[t]["citations"] += inst["citations"]
        if len(projected_insts) < 100:
            x, y = proj(inst["lon"], inst["lat"])
            cell = nearest_land(grid, owner, x, y)
            projected_insts.append({
                "id": inst["id"],
                "name": inst["name"],
                "type": t,
                "city": inst["city"],
                "muni": inst["muni"],
                "geoid": geoid_of(inst["muni"]),
                "state": inst["state"],
                "x": round(x, 2),
                "y": round(y, 2),
                "cell": cell,
                "works": inst["works"],
                "citations": inst["citations"],
                "h_index": inst["h_index"],
                "citedness_2yr": inst["citedness_2yr"],
            })

    type_summary = [
        {
            "type": t,
            "label": INST_TYPE_META[t][0],
            "color": INST_TYPE_META[t][1],
            "count": d["count"],
            "works": d["works"],
            "citations": d["citations"],
        }
        for t, d in sorted(type_agg.items(), key=lambda kv: -kv[1]["works"])
    ]

    tot_field_works = sum(f["works"] for f in sci["top_fields"]) or 1
    top_fields = [
        {**f, "share": round(f["works"] / tot_field_works, 4)}
        for f in sci["top_fields"][:12]
    ]

    top_inst = projected_insts[0] if projected_insts else {}
    science_doc = {
        "vintage": "OpenAlex (2015–2025) & StatBank Denmark HFUDD11 (2025)",
        "national": {
            "total_institutions": nat_sci["total_institutions"],
            "mapped_institutions": nat_sci["mapped_institutions"],
            "works_2024": nat_sci["works_2024"],
            "works_2025": nat_sci["works_2025"],
            "works_annual_avg": nat_sci["works_annual_avg"],
            "works_per_1k_yr": round(1000.0 * nat_sci["works_annual_avg"] / dk_pop, 2) if dk_pop else None,
            "top200_works": nat_sci["top200_works"],
            "top200_citations": nat_sci["top200_citations"],
            "phds": dk_phds,
            "phds_per_1k_adults": dk_phd_1k,
            "top_inst_name": top_inst.get("name"),
            "top_inst_works": top_inst.get("works"),
            "top_inst_citations": top_inst.get("citations"),
            "top_inst_h": top_inst.get("h_index"),
        },
        "types": type_summary,
        "by_year": sci["by_year"],
        "top_fields": top_fields,
        "institutions": projected_insts,
    }
    write_web("science.json", science_doc)

    # =========================================================================
    # 2. society.json (Crime + Livestock + Fascinating Facts + City Strip)
    # =========================================================================
    dk_c = soc["crime_detail"].get("000", {})
    trend = soc["crime_trend"]
    t_first = trend[0] if trend else {}
    t_last = trend[-1] if trend else {}

    penal = dk_c.get("criminal_code", 0)
    prop = dk_c.get("property", 0)
    bikes = dk_c.get("bicycle_theft", 0)
    fraud = dk_c.get("fraud", 0)
    shop = dk_c.get("shoplifting", 0)
    burg = dk_c.get("burglary", 0)
    rob = dk_c.get("robbery", 0)
    other_prop = max(0, prop - bikes - fraud - shop - burg - rob)

    crime_categories = [
        {"key": "fraud", "label": "Fraud & scams", "count": fraud, "color": "#d98a2b"},
        {"key": "bicycle_theft", "label": "Bicycle theft", "count": bikes, "color": "#4a86d6"},
        {"key": "shoplifting", "label": "Shoplifting", "count": shop, "color": "#9a7bc9"},
        {"key": "burglary", "label": "Residential burglary", "count": burg, "color": "#c95b7a"},
        {"key": "other_property", "label": "Other property", "count": other_prop, "color": "#6e879c"},
        {"key": "violent", "label": "Violent offences", "count": dk_c.get("violent", 0), "color": "#d64848"},
        {"key": "sexual", "label": "Sexual offences", "count": dk_c.get("sexual", 0), "color": "#e07655"},
        {"key": "other_penal", "label": "Other Penal Code", "count": dk_c.get("other_penal", 0) + rob, "color": "#8a8a78"},
    ]
    for cat in crime_categories:
        cat["share"] = round(cat["count"] / penal, 4) if penal else 0.0

    crime_national = {
        **dk_c,
        "penal_per_1k": round(1000.0 * penal / dk_pop, 1) if dk_pop else None,
        "violent_per_1k": round(1000.0 * dk_c.get("violent", 0) / dk_pop, 2) if dk_pop else None,
        "bike_per_1k": round(1000.0 * bikes / dk_pop, 2) if dk_pop else None,
        "bike_per_day": round(bikes / 365.0, 1),
        "burglary_per_1k": round(1000.0 * burg / dk_pop, 2) if dk_pop else None,
        "fraud_per_1k": round(1000.0 * fraud / dk_pop, 2) if dk_pop else None,
        "homicide_per_100k": round(100000.0 * dk_c.get("homicide", 0) / dk_pop, 2) if dk_pop else None,
        "penal_chg_10y": _pct_chg(t_first.get("criminal_code", 0), t_last.get("criminal_code", 0)),
        "burglary_chg_10y": _pct_chg(t_first.get("burglary", 0), t_last.get("burglary", 0)),
        "bike_chg_10y": _pct_chg(t_first.get("bicycle_theft", 0), t_last.get("bicycle_theft", 0)),
        "fraud_chg_10y": _pct_chg(t_first.get("fraud", 0), t_last.get("fraud", 0)),
        "robbery_chg_10y": _pct_chg(t_first.get("robbery", 0), t_last.get("robbery", 0)),
        "violent_chg_10y": _pct_chg(t_first.get("violent", 0), t_last.get("violent", 0)),
    }

    # --- Livestock vs Humans (HDYR07 2025) ---
    prov_pop: dict[str, int] = defaultdict(int)
    for code, (pfips, *_) in MUNICIPALITIES.items():
        prov_pop[pfips] += demo["pop_series"].get(code, {}).get(str(year)) or 0

    dk_live = soc["livestock"].get("000", {})
    live_areas = []
    for area_code, label, abbrs, pfips_list in HDYR_AREAS:
        lv = soc["livestock"].get(area_code, {})
        apop = sum(prov_pop[pf] for pf in pfips_list)
        pigs = lv.get("pigs", 0)
        cattle = lv.get("cattle", 0)
        live_areas.append({
            "code": area_code,
            "name": label,
            "states": abbrs,
            "population": apop,
            "pigs": pigs,
            "cattle": cattle,
            "sheep": lv.get("sheep", 0),
            "horses": lv.get("horses", 0),
            "pigs_per_person": round(pigs / apop, 2) if apop else 0.0,
            "cattle_per_person": round(cattle / apop, 2) if apop else 0.0,
        })
    live_areas.sort(key=lambda x: -x["pigs_per_person"])

    livestock_doc = {
        "year": 2025,
        "national": {
            "pigs": dk_live.get("pigs", 0),
            "cattle": dk_live.get("cattle", 0),
            "sheep": dk_live.get("sheep", 0),
            "horses": dk_live.get("horses", 0),
            "population": dk_pop,
            "pigs_per_person": round(dk_live.get("pigs", 0) / dk_pop, 2) if dk_pop else 0.0,
            "cattle_per_person": round(dk_live.get("cattle", 0) / dk_pop, 2) if dk_pop else 0.0,
        },
        "areas": live_areas,
    }

    # --- Per-municipality lookup for computing exact Fascinating Facts & City View strip ---
    m_data = {}
    for code, (pfips, mname, town, lon, lat) in MUNICIPALITIES.items():
        pop = demo["pop_series"].get(code, {}).get(str(year)) or 0
        cd = soc["crime_detail"].get(code, {})
        em = eds["by_municipality"].get(code, {})
        green_mw = (em.get("onshore_wind_mw") or 0.0) + (em.get("offshore_wind_mw") or 0.0) + (em.get("solar_mw") or 0.0)
        lib = soc["libraries"].get(code, {})
        sci_m = sci["by_muni"].get(code, {})
        m_data[code] = {
            "code": code,
            "name": mname,
            "state": PROVINCE_BY_FIPS[pfips]["abbr"],
            "pop": pop,
            "crime_rate": round(1000.0 * cd["criminal_code"] / pop, 1) if (pop and "criminal_code" in cd) else None,
            "violent_crime": round(1000.0 * cd["violent"] / pop, 2) if (pop and "violent" in cd) else None,
            "bike_theft": round(1000.0 * cd["bicycle_theft"] / pop, 2) if (pop and "bicycle_theft" in cd) else None,
            "burglary_rate": round(1000.0 * cd["burglary"] / pop, 2) if (pop and "burglary" in cd) else None,
            "life_exp": demo["life_exp"].get(code),
            "tax_rate": soc["tax"].get(code, {}).get("municipal"),
            "phd_per_1k": demo["education"].get(code, {}).get("phd_per_1k"),
            "summer_houses": soc["cottages"].get(code, {}).get("share"),
            "cottages_n": soc["cottages"].get(code, {}).get("cottages"),
            "library_visits": round(lib["visitors"] / pop, 2) if (pop and "visitors" in lib) else None,
            "voter_turnout": soc["turnout"].get(code, {}).get("rate"),
            "first_mother_age": soc["parents"].get(code, {}).get("first_mother"),
            "green_kw_pc": round((green_mw * 1000.0) / pop, 2) if pop else None,
            "sci_works": sci_m.get("works", 0),
        }

    def _pick(key: str, highest: bool = True, min_pop: int = 0):
        cands = [m for m in m_data.values() if m[key] is not None and m["pop"] >= min_pop]
        return max(cands, key=lambda m: m[key]) if highest else min(cands, key=lambda m: m[key])

    top_bike = _pick("bike_theft", True)
    safest_muni = _pick("crime_rate", False, min_pop=10000)
    top_cottage = _pick("summer_houses", True)
    top_phd = _pick("phd_per_1k", True)
    min_tax = _pick("tax_rate", False)
    max_tax = _pick("tax_rate", True)
    top_lib = _pick("library_visits", True, min_pop=10000)
    top_turnout = _pick("voter_turnout", True)
    low_turnout = _pick("voter_turnout", False)
    top_green = _pick("green_kw_pc", True)
    top_life = _pick("life_exp", True)
    young_mom = _pick("first_mother_age", False)
    old_mom = _pick("first_mother_age", True, min_pop=10000)
    top_pig_area = live_areas[0]
    novo = next((x for x in sci["institutions"] if "novo nordisk" in x["name"].lower()), None)

    def _fact(fid, tag, title, stat, detail, source, lens, muni_code=None, state_abbr=None):
        f = {
            "id": fid, "tag": tag, "title": title, "stat": stat,
            "detail": detail, "source": source, "lens": lens,
        }
        if muni_code and muni_code in MUNICIPALITIES:
            x, y, cell = _muni_pt(muni_code)
            f.update({
                "geoid": geoid_of(muni_code),
                "muni": MUNICIPALITIES[muni_code][1],
                "city_id": city_id_of(muni_code),
                "state": MUNICIPALITIES[muni_code][0],
                "state_abbr": PROVINCE_BY_FIPS[MUNICIPALITIES[muni_code][0]]["abbr"],
                "x": x, "y": y, "cell": cell,
            })
        elif state_abbr:
            f["state_abbr"] = state_abbr
        return f

    facts = [
        _fact(
            "pigs_vs_people", "Agriculture", "Nearly 2 pigs per Dane",
            f"{livestock_doc['national']['pigs_per_person']:.2f} pigs / person",
            f"Denmark has {livestock_doc['national']['pigs']:,} pigs vs {dk_pop:,} people (plus {livestock_doc['national']['cattle']:,} cattle). {top_pig_area['name']} leads with {top_pig_area['pigs_per_person']:.1f} pigs per resident.",
            "StatBank HDYR07 2025", "crop", state_abbr=top_pig_area["states"][0],
        ),
        _fact(
            "bike_theft", "Urban life", "121 stolen bicycles every day",
            f"{bikes:,} / yr",
            f"Bicycle thefts make up {100.0 * bikes / penal:.1f}% of all Danish Penal Code offences. {top_bike['name']} leads at {top_bike['bike_theft']:.1f} stolen bikes per 1,000 residents.",
            "StatBank STRAF11 2025", "bike_theft", muni_code=top_bike["code"],
        ),
        _fact(
            "burglary_drop", "Crime trend", "Burglaries cut in half in a decade",
            f"{crime_national['burglary_chg_10y'] * 100:.0f}% (2015–25)",
            f"Residential burglaries plunged from {t_first.get('burglary', 0):,} in 2015 to {burg:,} in 2025, while online & financial fraud surged +{crime_national['fraud_chg_10y'] * 100:.0f}% to {fraud:,}.",
            "StatBank STRAF11 2015–2025", "burglary_rate", muni_code="101",
        ),
        _fact(
            "safest_muni", "Safety", f"Safest kommune: {safest_muni['name']}",
            f"{safest_muni['crime_rate']:.1f} / 1,000",
            f"Lowest reported Penal Code rate among municipalities of 10,000+ residents (DK avg {crime_national['penal_per_1k']:.1f}). Denmark recorded just {dk_c.get('homicide', 0)} homicides in 2025 ({crime_national['homicide_per_100k']:.2f} per 100K).",
            "StatBank STRAF11 2025", "crime_rate", muni_code=safest_muni["code"],
        ),
        _fact(
            "summer_houses", "Coastal culture", f"Sommerhus capital: {top_cottage['name']}",
            f"{top_cottage['summer_houses'] * 100:.1f}% cottages",
            f"{top_cottage['cottages_n']:,} of {top_cottage['name']}'s dwellings are holiday cottages. Nationwide, Denmark counts {soc['cottages']['000']['cottages']:,} summer houses (7.6% of all dwellings).",
            "StatBank BOL101 2026", "summer_houses", muni_code=top_cottage["code"],
        ),
        _fact(
            "phd_capital", "Research", f"PhD powerhouse: {top_phd['name']}",
            f"{top_phd['phd_per_1k']:.1f} PhDs / 1K",
            f"Home to DTU, {top_phd['name']} has 3.7× Denmark's average PhD density ({dk_phd_1k:.1f} per 1,000 adults 25–69; {dk_phds:,} PhDs nationwide).",
            "StatBank HFUDD11 2025", "phd_density", muni_code=top_phd["code"],
        ),
        _fact(
            "science_punch", "Science", "Global research heavyweight",
            f"{science_doc['national']['works_per_1k_yr']:.1f} papers / 1K / yr",
            f"Denmark publishes ~{nat_sci['works_annual_avg']:,} scholarly works/yr across {nat_sci['total_institutions']} institutions. UCPH alone has {top_inst.get('citations', 0)/1e6:.1f}M citations"
            + (f", and {novo['name']} has {novo['works']:,} papers." if novo else "."),
            "OpenAlex 2015–2025", "sci_output", muni_code="101",
        ),
        _fact(
            "tax_divide", "Public finance", "The Kommuneskat tax spread",
            f"{min_tax['tax_rate']:.2f}% – {max_tax['tax_rate']:.2f}%",
            f"{min_tax['name']} charges Denmark's lowest municipal income tax ({min_tax['tax_rate']:.2f}%), while {max_tax['name']} charges the highest ({max_tax['tax_rate']:.2f}%) — a {max_tax['tax_rate'] - min_tax['tax_rate']:.2f} pt spread.",
            "StatBank PSKAT 2026", "tax_rate", muni_code=max_tax["code"],
        ),
        _fact(
            "libraries", "Culture", "33.4 million library visits",
            f"{soc['libraries']['000']['visitors'] / dk_pop:.1f} visits / Dane",
            f"Public libraries drew {soc['libraries']['000']['visitors']/1e6:.1f}M visits and hosted {soc['libraries']['000']['events']:,} events in 2025. {top_lib['name']} leads larger kommuner at {top_lib['library_visits']:.1f} visits/resident.",
            "StatBank BIB2B 2025", "library_visits", muni_code=top_lib["code"],
        ),
        _fact(
            "voter_turnout", "Democracy", f"Civic champion: {top_turnout['name']}",
            f"{top_turnout['voter_turnout'] * 100:.1f}% turnout",
            f"{top_turnout['name']} posted Denmark's highest turnout in the Nov 2025 municipal elections — {(top_turnout['voter_turnout'] - low_turnout['voter_turnout']) * 100:.1f} points ahead of {low_turnout['name']} ({low_turnout['voter_turnout'] * 100:.1f}%).",
            "StatBank KVRES 2025", "voter_turnout", muni_code=top_turnout["code"],
        ),
        _fact(
            "green_power", "Green transition", f"Green super-generator: {top_green['name']}",
            f"{top_green['green_kw_pc']:.1f} kW / resident",
            f"{top_green['name']} hosts {top_green['green_kw_pc']:.1f} kW of installed wind & solar capacity per resident — dwarfing major cities and powering Denmark's green grid.",
            "Energinet EDS 2026", "green_kw_pc", muni_code=top_green["code"],
        ),
        _fact(
            "longevity_parents", "Demographics", f"Longest life: {top_life['name']}",
            f"{top_life['life_exp']:.1f} years",
            f"Life expectancy peaks at {top_life['life_exp']:.1f} yrs in {top_life['name']}. First-time mothers average {young_mom['first_mother_age']:.1f} yrs in {young_mom['name']} vs {old_mom['first_mother_age']:.1f} yrs in {old_mom['name']}.",
            "StatBank HISBK & FOD111", "life_exp", muni_code=top_life["code"],
        ),
    ]

    # --- Per-city aggregated local facts & safety strip (for City View!) ---
    city_defs = build_city_definitions()
    by_city = {}
    metrics_wavg = [
        "crime_rate", "violent_crime", "bike_theft", "burglary_rate", "life_exp",
        "tax_rate", "phd_per_1k", "summer_houses", "library_visits", "voter_turnout",
        "first_mother_age", "green_kw_pc",
    ]
    for cdef in city_defs:
        codes = cdef["codes"]
        row = {}
        for k in metrics_wavg:
            num, den = 0.0, 0.0
            for mc in codes:
                mv = m_data[mc][k]
                mp = m_data[mc]["pop"]
                if mv is not None and mp > 0:
                    num += mv * mp
                    den += mp
            row[k] = round(num / den, 4 if k in ("summer_houses", "voter_turnout") else 2) if den > 0 else None
        row["sci_works"] = sum(m_data[mc]["sci_works"] for mc in codes)
        by_city[cdef["id"]] = row

    dk_green_mw = sum(
        (em.get("onshore_wind_mw") or 0) + (em.get("offshore_wind_mw") or 0) + (em.get("solar_mw") or 0)
        for em in eds["by_municipality"].values()
    )
    national_strip = {
        "crime_rate": crime_national["penal_per_1k"],
        "violent_crime": crime_national["violent_per_1k"],
        "bike_theft": crime_national["bike_per_1k"],
        "burglary_rate": crime_national["burglary_per_1k"],
        "life_exp": demo["life_exp"].get("000"),
        "tax_rate": soc["tax"].get("000", {}).get("municipal"),
        "phd_per_1k": dk_phd_1k,
        "summer_houses": soc["cottages"].get("000", {}).get("share"),
        "library_visits": round(soc["libraries"]["000"]["visitors"] / dk_pop, 2) if dk_pop else None,
        "voter_turnout": soc["turnout"].get("000", {}).get("rate"),
        "first_mother_age": soc["parents"].get("000", {}).get("first_mother"),
        "green_kw_pc": round((dk_green_mw * 1000.0) / dk_pop, 2) if dk_pop else None,
    }

    society_doc = {
        "vintage": "StatBank Denmark 2025–2026 (STRAF11, PSKAT, BOL101, BIB2B, KVRES, FOD111, HDYR07, HFUDD11, HISBK) · Energinet · OpenAlex",
        "crime": {
            "year": 2025,
            "national": crime_national,
            "categories": crime_categories,
            "trend": trend,
        },
        "livestock": livestock_doc,
        "facts": facts,
        "national": national_strip,
        "by_city": by_city,
    }
    write_web("society.json", society_doc)
    print(
        f"    science.json ({len(projected_insts)} institutions, {len(top_fields)} fields) · "
        f"society.json ({len(facts)} facts, {len(live_areas)} livestock areas, {len(by_city)} cities)"
    )
