"""Build lenses.json (31 Danish map lenses) and counties.json (all 98 Danish municipalities for Explorer)."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS, city_id_of, geoid_of
from ..core.geo import MapProjection
from ..core.hexgrid import SQRT3, HexGrid
from ..core.store import load_interim, write_web
from .nation_states_cities import nearest_land

REQUIRES = [
    "_world",
    "dst_demographics",
    "dst_economy",
    "dst_transport",
    "dst_society",
    "openalex_dk",
    "energidata",
    "dk_sites",
    "cities.json",
]
PRODUCES = ["lenses.json", "counties.json"]

GROUPS = [
    {"id": "people", "name": "People"},
    {"id": "prosperity", "name": "Prosperity"},
    {"id": "knowledge", "name": "Knowledge"},
    {"id": "safety", "name": "Crime & safety", "icon": "m-guard"},
    {"id": "life", "name": "Daily life"},
    {"id": "faith", "name": "Faith"},
    {"id": "hazards", "name": "Hazards"},
    {"id": "land", "name": "Land"},
]

DOMAIN_NOTE = " Colours span the 2nd–98th percentile of hexes; values beyond are drawn at the end colours."


def nice(v: float, up: bool) -> float:
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float]:
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return [0.1, 1.0] if log else [0.0, 1.0]
    lo = vals[int(0.02 * (len(vals) - 1))]
    hi = vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    if log and lo <= 0:
        lo = nice(vals[0], False)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1] * 1.1 + 1e-6, True)]


def build() -> None:
    w = load_interim("_world")
    demo = load_interim("dst_demographics")
    econ = load_interim("dst_economy")
    trans = load_interim("dst_transport")
    soc = load_interim("dst_society")
    sci = load_interim("openalex_dk")
    eds = load_interim("energidata")
    sites = load_interim("dk_sites")

    grid = HexGrid(**w["grid"])
    proj = MapProjection(**w["projection"])
    owner = w["owner"]
    samples = w["county_samples"]
    muni_codes = w["muni_codes"]
    n = grid.size
    year = demo["year"]
    hex_area = 1.5 * SQRT3 * (grid.radius ** 2)

    # Stormflod / storm declarations per municipality since 1999 (Naturskaderådet)
    storm_counts: Counter[str] = Counter()
    for ev in sites["storm_events"]:
        for m in set(ev["munis"]):
            storm_counts[m] += 1

    # 1. Compute per-municipality metrics (aligned with muni_codes order = world.json counties order)
    m_pop: list[int] = []
    m_area: list[float] = []
    m_vals: dict[str, list[float | int | str | None]] = defaultdict(list)

    # Compute life expectancy + crime z-score composite for "amenities" (Wellbeing index, 100 = average kommune)
    le_vals = [demo["life_exp"].get(c) for c in muni_codes]
    crime_rates = []
    for c in muni_codes:
        p = demo["pop_series"].get(c, {}).get(str(year)) or 0
        cr = soc["crime_detail"].get(c, {}).get("criminal_code")
        if cr is None:
            cr = demo["crime"].get(c, {}).get("criminal_code")
        crime_rates.append((1000.0 * cr / p) if (cr is not None and p > 0) else None)

    def _mean_sd(xs):
        v = [x for x in xs if x is not None]
        if not v:
            return 0.0, 1.0
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / len(v)) or 1.0
        return mu, sd

    le_mu, le_sd = _mean_sd(le_vals)
    cr_mu, cr_sd = _mean_sd(crime_rates)

    # Faith tradition categories (Danish Folkekirken membership tiers — clear, factual, zero invented religions!)
    FAITH_CATS = [
        {"id": "high_folkekirke", "name": "Strong Folkekirken (≥80%)", "color": "#4f86c6", "description": "≥ 80% of residents are members of the Evangelical Lutheran Church of Denmark (Folkekirken)."},
        {"id": "mid_folkekirke", "name": "Majority Folkekirken (70–79%)", "color": "#6aa89b", "description": "70–79% of residents are members of Folkekirken."},
        {"id": "mod_folkekirke", "name": "Moderate Folkekirken (60–69%)", "color": "#d6a84f", "description": "60–69% of residents are members of Folkekirken."},
        {"id": "secular_urban", "name": "Secular / pluralist (<60%)", "color": "#c96a5b", "description": "Under 60% of residents are members of Folkekirken (primarily Greater Copenhagen & major urban cores)."},
    ]

    for idx, code in enumerate(muni_codes):
        pfips, mname, town, lon, lat = MUNICIPALITIES[code]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        pop = demo["pop_series"].get(code, {}).get(str(year)) or 0
        area = demo["area_km2"].get(code) or 1.0
        dens = round(pop / area, 1) if area > 0 else None
        m_pop.append(pop)
        m_area.append(area)

        inc = econ["income"].get(code, {}).get("disposable_avg")
        hv = econ["home_value"].get(code, {}).get("residential_avg")
        gini = econ["gini"].get(code, {}).get("gini")
        age = demo["ages"].get(code, {}).get("median")
        fb = demo["ancestry"].get(code, {}).get("foreign_born_share")
        edu_d = demo["education"].get(code, {})
        edu = edu_d.get("bachelors_plus")
        phd_1k = edu_d.get("phd_per_1k")
        ev = trans["ev_by_muni"].get(code, {}).get("ev_share")
        comm = econ["commute_km"].get(code)
        ho = econ["homeownership"].get(code, {}).get("share")
        unemp = econ["unemployment"].get(code)
        le = le_vals[idx]
        cr = crime_rates[idx]
        amen = None
        if le is not None and cr is not None:
            z_le = (le - le_mu) / le_sd
            z_cr = (cr - cr_mu) / cr_sd
            amen = round(100.0 + 10.0 * (0.65 * z_le - 0.35 * z_cr), 1)

        # Detailed crime rates per 1,000 residents (STRAF11 2025)
        cd = soc["crime_detail"].get(code, {})
        per1k = lambda key: round(1000.0 * cd[key] / pop, 2) if (pop > 0 and key in cd) else None
        violent_cr = per1k("violent")
        bike_cr = per1k("bicycle_theft")
        burg_cr = per1k("burglary")
        fraud_cr = per1k("fraud")

        # Society & curious facts metrics
        tax_d = soc["tax"].get(code, {})
        tax_rate = tax_d.get("municipal")
        church_tax = tax_d.get("church")
        summer_share = soc["cottages"].get(code, {}).get("share")
        lib_d = soc["libraries"].get(code, {})
        lib_visits = round(lib_d["visitors"] / pop, 2) if (pop > 0 and "visitors" in lib_d) else None
        turnout = soc["turnout"].get(code, {}).get("rate")
        first_mother = soc["parents"].get(code, {}).get("first_mother")

        # OpenAlex institutional output per 1,000 residents (0.0 for municipalities with no top-200 institution)
        sci_m = sci["by_muni"].get(code)
        sci_works_1k = round(1000.0 * sci_m["works"] / pop, 1) if (sci_m and pop > 0) else 0.0

        # Installed green wind + solar capacity (kW per resident, Energi Data Service 2026)
        em = eds["by_municipality"].get(code, {})
        green_mw = (em.get("onshore_wind_mw") or 0.0) + (em.get("offshore_wind_mw") or 0.0) + (em.get("solar_mw") or 0.0)
        green_kw_pc = round((green_mw * 1000.0) / pop, 2) if pop > 0 else None

        church_pct = demo["church"].get(code, {}).get("pct")
        if church_pct is None:
            ft_idx, ft_id = None, None
        elif church_pct >= 80.0:
            ft_idx, ft_id = 0, "high_folkekirke"
        elif church_pct >= 70.0:
            ft_idx, ft_id = 1, "mid_folkekirke"
        elif church_pct >= 60.0:
            ft_idx, ft_id = 2, "mod_folkekirke"
        else:
            ft_idx, ft_id = 3, "secular_urban"

        dis = int(storm_counts.get(code, 0))

        m_vals["density"].append(dens)
        m_vals["income"].append(inc)
        m_vals["home_value"].append(hv)
        m_vals["poverty"].append(gini)  # Gini inequality in prosperity group
        m_vals["median_age"].append(age)
        m_vals["foreign_born"].append(fb)
        m_vals["bachelors"].append(edu)
        m_vals["phd_per_1k"].append(phd_1k)
        m_vals["sci_works_per_1k"].append(sci_works_1k)
        m_vals["broadband"].append(ev)  # Electric car share (%) in knowledge/transition group
        m_vals["commute"].append(comm)
        m_vals["homeownership"].append(ho)
        m_vals["uninsured"].append(round(unemp, 4) if unemp is not None else None)
        m_vals["life_exp"].append(le)
        m_vals["crime_rate"].append(round(cr, 1) if cr is not None else None)
        m_vals["violent_crime"].append(violent_cr)
        m_vals["bike_theft"].append(bike_cr)
        m_vals["burglary_rate"].append(burg_cr)
        m_vals["fraud_rate"].append(fraud_cr)
        m_vals["tax_rate"].append(tax_rate)
        m_vals["church_tax"].append(church_tax)
        m_vals["summer_houses"].append(summer_share)
        m_vals["library_visits"].append(lib_visits)
        m_vals["voter_turnout"].append(turnout)
        m_vals["first_mother_age"].append(first_mother)
        m_vals["green_kw_pc"].append(green_kw_pc)
        m_vals["amenities"].append(amen)
        m_vals["faith"].append(church_pct)
        m_vals["faith_tradition_idx"].append(ft_idx)
        m_vals["faith_tradition"].append(ft_id)
        m_vals["disasters"].append(dis)

    # 2. Spread municipality population across hexes using the 7-point samples (exact population conservation!)
    muni_sample_total = Counter()
    for i in range(n):
        if owner[i] < 0:
            continue
        for m in samples[i]:
            if m >= 0:
                muni_sample_total[m] += 1

    # Fallback cell for tiny municipalities that no sample hit
    fallback_cell: dict[int, int] = {}
    for m_idx, code in enumerate(muni_codes):
        if muni_sample_total[m_idx] == 0:
            _, _, _, lon, lat = MUNICIPALITIES[code]
            x, y = proj(lon, lat)
            fallback_cell[m_idx] = nearest_land(grid, owner, x, y)

    # hex_weights[i] = list of (m_idx, people_in_hex_from_m)
    hex_weights: list[list[tuple[int, float]]] = [[] for _ in range(n)]
    for i in range(n):
        if owner[i] < 0:
            continue
        cnt = Counter(m for m in samples[i] if m >= 0)
        for m_idx, k in cnt.items():
            share = k / muni_sample_total[m_idx]
            hex_weights[i].append((m_idx, m_pop[m_idx] * share))
    for m_idx, cell in fallback_cell.items():
        hex_weights[cell].append((m_idx, float(m_pop[m_idx])))

    def spread_density() -> list[float | None]:
        out: list[float | None] = [None] * n
        for i in range(n):
            if owner[i] < 0:
                continue
            people = sum(wt for _, wt in hex_weights[i])
            s_i = samples[i]
            land_share = (sum(1 for m in s_i if m >= 0) / len(s_i)) if s_i else 1.0
            area = hex_area * max(land_share, 1 / 7)
            out[i] = round(people / area, 2)
        return out

    def spread_mean(key: str, decimals: int = 4, as_int: bool = False) -> list[float | int | None]:
        arr = m_vals[key]
        out: list[float | int | None] = [None] * n
        for i in range(n):
            if owner[i] < 0:
                continue
            num, den = 0.0, 0.0
            for m_idx, wt in hex_weights[i]:
                v = arr[m_idx]
                if v is not None and wt > 0:
                    num += float(v) * wt
                    den += wt
            if den > 0:
                val = num / den
                out[i] = int(round(val)) if as_int else round(val, decimals)
        return out

    def spread_category(key: str) -> list[int | None]:
        arr = m_vals[key]
        out: list[int | None] = [None] * n
        for i in range(n):
            if owner[i] < 0:
                continue
            by_cat: dict[int, float] = defaultdict(float)
            for m_idx, wt in hex_weights[i]:
                v = arr[m_idx]
                if v is not None and wt > 0:
                    by_cat[int(v)] += wt
            if by_cat:
                out[i] = max(by_cat.items(), key=lambda kv: kv[1])[0]
        return out

    def land_lens(pct_key: str) -> list[float | None]:
        arr = w["pct"][pct_key]
        return [round(arr[i] / 100.0, 3) if owner[i] >= 0 else None for i in range(n)]

    # 3. Assemble all 31 Denmark Lenses!
    lenses_spec = [
        # --- People ---
        ("density", "people", "Population", "l-people", "👥", "people / km²", "int", "log", "neutral", "dst_demographics",
         ["#0d0826", "#3d0f6e", "#7e2482", "#bf3966", "#ee6f46", "#fcbe58", "#fcfdbf"],
         "Residents per km² of land (StatBank FOLK1A 2026). Each municipality's population is distributed across its hexes proportionally to land overlap.",
         None, spread_density(), None),
        ("age", "people", "Median age", "l-age", "🎂", "years", "years", "linear", "neutral", "dst_demographics",
         ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"],
         "Median age of residents computed from single-year age counts (StatBank FOLK1A 2026).",
         None, spread_mean("median_age", 1), None),
        ("foreign_born", "people", "Immigrants", "l-foreign-born", "🌍", "share of residents who are immigrants", "pct", "linear", "neutral", "dst_demographics",
         ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"],
         "Share of residents classified as immigrants born abroad (StatBank FOLK1C 2026).",
         None, spread_mean("foreign_born", 4), None),
        ("first_mother_age", "people", "First-time mothers", "l-age", "👶", "avg age, years", "years", "linear", "neutral", "dst_society",
         ["#171c36", "#36407a", "#6563a1", "#a37ca8", "#de9f9c", "#fce0c5"],
         "Average age of first-time mothers by municipality (StatBank FOD111 2025; Denmark average 30.4 years).",
         None, spread_mean("first_mother_age", 1), None),

        # --- Prosperity ---
        ("income", "prosperity", "Income", "l-income", "💵", "average disposable income, DKK", "usd", "linear", "good", "dst_economy",
         ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"],
         "Average annual disposable income per resident aged 15+ in DKK (StatBank INDKP101 2025).",
         None, spread_mean("income", 0), None),
        ("home", "prosperity", "Home value", "l-home", "🏠", "average residential market value, DKK", "usd", "log", "neutral", "dst_economy",
         ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"],
         "Average residential real estate market value (one-family houses & flats, DKK) by municipality (StatBank EJDFOE1 2025).",
         None, spread_mean("home_value", 0), None),
        ("poverty", "prosperity", "Inequality (Gini)", "l-poverty", "⚖️", "Gini coefficient of disposable income", "pct", "linear", "bad", "dst_economy",
         ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
         "Gini coefficient on equivalised disposable income by municipality (StatBank IFOR41 2025; higher = wider income spread, e.g. Gentofte/Rudersdal & university hubs).",
         "Measures income dispersion (Gini), not absolute poverty.", spread_mean("poverty", 4), None),
        ("tax_rate", "prosperity", "Municipal tax", "y-gold", "🏛️", "% (kommuneskat)", "float", "linear", "bad", "dst_society",
         ["#0c2a3a", "#1f5a75", "#4c8e99", "#97bd8e", "#e0c86d", "#e86f4c"],
         "2026 municipal income tax rate (kommuneskat %) set by each Danish municipality (StatBank PSKAT 2026). Ranges from 23.39% in København to 26.30% on Læsø.",
         "Municipal personal income tax rate (excluding national bottom/top tax & voluntary church tax).", spread_mean("tax_rate", 2), None),

        # --- Knowledge ---
        ("bachelors", "knowledge", "Degrees", "l-degrees", "🎓", "adults 25–69 with a bachelor's or master's degree", "pct", "linear", "good", "dst_demographics",
         ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"],
         "Share of residents aged 25–69 whose highest completed education is a bachelor's, master's or PhD degree (StatBank HFUDD11 2025).",
         None, spread_mean("bachelors", 4), None),
        ("phd_density", "knowledge", "PhD holders", "y-science", "🧪", "PhDs / 1,000 adults", "float", "linear", "good", "dst_demographics",
         ["#091833", "#1b3a75", "#3566b5", "#6096de", "#9ec9f5", "#eef7ff"],
         "Residents aged 25–69 holding a PhD / doctoral degree (H80) per 1,000 adults (StatBank HFUDD11 2025; Denmark total: 51,949 PhDs).",
         None, spread_mean("phd_per_1k", 1), None),
        ("sci_output", "knowledge", "Scientific output", "w-university", "🔬", "OpenAlex works / 1,000", "float", "log", "good", "openalex_dk",
         ["#0c1226", "#232a63", "#4947a3", "#7e68cc", "#b993e8", "#f3e3ff"],
         "Cumulative scholarly publications affiliated with Denmark's top 200 OpenAlex research institutions (universities, university hospitals, R&D firms) per 1,000 municipal residents.",
         "Reflects institutional affiliation locations (OpenAlex top 200 Danish institutions); municipalities without a top-200 institution appear at the base colour.",
         spread_mean("sci_works_per_1k", 1), [1.0, 2000.0]),
        ("broadband", "knowledge", "Electric cars", "l-broadband", "⚡", "share of passenger cars that are pure EVs", "pct", "linear", "good", "dst_transport",
         ["#0c1e2e", "#164863", "#227d8a", "#4ab699", "#9be29c", "#ecffd2"],
         "Share of registered passenger cars powered solely by electricity in each municipality (StatBank BIL54, October 2026).",
         None, spread_mean("broadband", 4), None),

        # --- Crime & safety ---
        ("crime_rate", "safety", "Crime rate", "m-guard", "🚨", "offences / 1,000", "float", "linear", "bad", "dst_society",
         ["#0f242c", "#1d4b52", "#4e7c63", "#c4a84f", "#e06d3b", "#b8222a"],
         "Reported Penal Code (Straffeloven) criminal offences per 1,000 residents in 2025 (StatBank STRAF11; Denmark average: 50.8 / 1,000).",
         "Includes reported property, violent, sexual and other Penal Code offences; city centres record offences involving commuters and visitors as well as residents.",
         spread_mean("crime_rate", 1), None),
        ("violent_crime", "safety", "Violent crime", "m-range", "⚠️", "offences / 1,000", "float", "linear", "bad", "dst_society",
         ["#14192b", "#2d3559", "#694169", "#b34457", "#e36d4b", "#ffd1a8"],
         "Reported violent Penal Code offences (assault, threats, violence against public officials, homicide) per 1,000 residents in 2025 (StatBank STRAF11).",
         None, spread_mean("violent_crime", 2), None),
        ("bike_theft", "safety", "Bicycle theft", "l-commute", "🚲", "thefts / 1,000", "float", "linear", "bad", "dst_society",
         ["#111f2b", "#234a5e", "#4b8287", "#a8ad6b", "#e88b47", "#d93636"],
         "Reported bicycle thefts per 1,000 residents in 2025 (StatBank STRAF11 code 1345). Denmark recorded 44,043 stolen bicycles in 2025 (~121 per day).",
         None, spread_mean("bike_theft", 2), None),
        ("burglary_rate", "safety", "Burglaries", "l-home", "🔓", "burglaries / 1,000", "float", "linear", "bad", "dst_society",
         ["#121d26", "#264354", "#557175", "#b59b65", "#de6d43", "#ba2732"],
         "Reported residential burglaries (houses, flats & cottages) per 1,000 residents in 2025 (StatBank STRAF11 code 1320). National burglaries fell 52% from 2015 to 2025.",
         None, spread_mean("burglary_rate", 2), None),

        # --- Daily life ---
        ("life_exp", "life", "Life expectancy", "l-amenities", "💚", "years at birth", "years", "linear", "good", "dst_demographics",
         ["#2c1424", "#662845", "#9c5261", "#c78b6b", "#a8c77f", "#e8f7c3"],
         "Official life expectancy at birth by municipality, 2021–2025 average (StatBank HISBK).",
         None, spread_mean("life_exp", 1), None),
        ("summer_houses", "life", "Summer houses", "w-park", "🏖️", "share of dwellings that are holiday cottages", "pct", "linear", "neutral", "dst_society",
         ["#131f2e", "#204c6e", "#2f8394", "#6cb89c", "#d6d47e", "#fff4b8"],
         "Share of all dwellings classified as holiday cottages / summer houses (sommerhuse, StatBank BOL101 2026). Peaks at 60% in Odsherred and 58% on Fanø.",
         None, spread_mean("summer_houses", 4), None),
        ("library_visits", "life", "Library visits", "pedia", "📚", "visits / resident", "float", "linear", "good", "dst_society",
         ["#1d152b", "#452a6b", "#784499", "#ad6bb0", "#de9eb8", "#fce6df"],
         "Annual public library visits per resident in 2025 (StatBank BIB2B; 33.4 million visits nationwide, ~5.5 per Dane).",
         "Fanø shares library statistics with neighbouring municipalities and is shown as no data.", spread_mean("library_visits", 2), None),
        ("voter_turnout", "life", "Voter turnout", "d-government-plaza", "🗳️", "2025 municipal election turnout", "pct", "linear", "good", "dst_society",
         ["#2b121b", "#6e2934", "#b55d47", "#dba05a", "#a3c97b", "#dff5c4"],
         "Voter turnout in Denmark's November 2025 municipal council elections (StatBank KVRES; national average 69.2%, peaking at 85.7% on Fanø).",
         None, spread_mean("voter_turnout", 4), None),
        ("commute", "life", "Commute distance", "l-commute", "🚗", "km one way", "float", "linear", "bad", "dst_economy",
         ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"],
         "Mean one-way commuting distance in kilometres for employed residents (StatBank AFSTB4 2025).",
         None, spread_mean("commute", 1), None),
        ("homeownership", "life", "Homeowners", "l-homeownership", "🔑", "share of occupied dwellings lived in by owners", "pct", "linear", "neutral", "dst_economy",
         ["#1c2414", "#445c27", "#76933c", "#acc05e", "#dce092", "#faf8d4"],
         "Share of occupied residential dwellings lived in by their owner (StatBank BOL101 2026).",
         None, spread_mean("homeownership", 4), None),
        ("uninsured", "life", "Unemployment", "l-uninsured", "📉", "unemployed share of labour force", "pct", "linear", "bad", "dst_economy",
         ["#0f1c2e", "#2f405c", "#6c5266", "#b85458", "#e88462", "#fce0b8"],
         "Full-time unemployed persons as a percentage of the labour force (StatBank AULP01 2025).",
         None, spread_mean("uninsured", 4), None),
        ("amenities", "life", "Wellbeing & life", "l-amenities", "❤️", "index (100 = average kommune)", "float", "linear", "good", "dst_demographics",
         ["#2d1438", "#5f286e", "#8f458c", "#c27392", "#e8ae8e", "#fbf0c4"],
         "Composite index (100 = average Danish municipality): +65% life expectancy at birth (StatBank HISBK 2021–2025) and −35% criminal-code offences per 1,000 residents (STRAF11 2025), standardised across all 98 municipalities.",
         "Composite of official longevity and reported crime statistics, not a subjective happiness survey.", spread_mean("amenities", 1), None),

        # --- Faith ---
        ("faith", "faith", "Folkekirken", "l-faith", "⛪", "members per 100 residents", "float", "linear", "neutral", "dst_demographics",
         ["#17142b", "#313366", "#4b6296", "#7496bd", "#b0cde0", "#eef6fc"],
         "Share of residents who are members of the Evangelical Lutheran Church of Denmark (Folkekirken, StatBank KM6 2026).",
         "Counts official registered members of Folkekirken; non-members include both secular residents and other faiths.", spread_mean("faith", 1), [0, 100]),
        ("faith_tradition", "faith", "Church membership tier", "l-faith-tradition", "🕍", "membership bracket", "category", "linear", "neutral", "dst_demographics",
         [c["color"] for c in FAITH_CATS],
         "Folkekirken membership bracket per municipality (StatBank KM6 2026): contrasts Denmark's strongly Lutheran rural West/North Jutland (80%+) against secular Greater Copenhagen (<60%).",
         "Bracketed from official Folkekirken registration (KM6 2026).", spread_category("faith_tradition_idx"), [0, len(FAITH_CATS) - 1]),

        # --- Hazards ---
        ("disasters", "hazards", "Stormflod & storms", "l-disasters", "🌊", "major storm events (1999–2025)", "int", "linear", "bad", "dk_sites",
         ["#111e2b", "#204766", "#31798a", "#78a87e", "#dfb85b", "#f46d43"],
         "Count of major Naturskaderådet / Stormrådet declared storm surges (stormflod) and extreme windstorms affecting each municipality since December 1999 (incl. Anatol 1999, Erwin 2005, Copenhagen Cloudburst 2011, Bodil/Allan 2013, Axel 2017, Malik 2022, Østersøstormfloden Oct 2023).",
         "Counts major declared stormflod & extreme weather events since 1999; coastal and fjord municipalities are hit most often.", spread_mean("disasters", 0, as_int=True), None),

        # --- Land & Renewables ---
        ("green_kw_pc", "land", "Green power / person", "r-wind", "🌬️", "kW wind + solar / resident", "float", "log", "good", "energidata",
         ["#0c1e24", "#15464f", "#267a73", "#58b07b", "#a9db79", "#f2fca8"],
         "Installed onshore wind, offshore wind and solar PV capacity in kilowatts per municipal resident (Energinet Energi Data Service 2026).",
         None, spread_mean("green_kw_pc", 2), None),
        ("forest", "land", "Forest", "l-forest", "🌲", "share of hex land covered by trees", "pct", "linear", "neutral", "worldcover",
         ["#171e12", "#263f1e", "#38682b", "#57923d", "#8cc061", "#d4eb9c"],
         "Share of land in each hex classified as tree cover (beech woodlands & conifer plantations) in ESA WorldCover 2021.",
         None, land_lens("forest"), None),
        ("crop", "land", "Farmland", "l-farmland", "🌾", "share of hex land in cropland", "pct", "linear", "neutral", "worldcover",
         ["#1d1a0d", "#4c4116", "#877522", "#beaa38", "#e5d76b", "#fcf8b8"],
         "Share of land in each hex classified as cultivated cropland in ESA WorldCover 2021 (~60% of Denmark).",
         None, land_lens("crop"), None),
        ("developed", "land", "Built-up", "l-developed", "🏙️", "share of hex land built-up", "pct", "linear", "neutral", "worldcover",
         ["#13151a", "#313644", "#5c5d73", "#94849a", "#ccaeb6", "#fae4e1"],
         "Share of land in each hex classified as urban / built-up surfaces in ESA WorldCover 2021.",
         None, land_lens("developed"), None),
    ]

    lenses_out = []
    for (lid, grp, name, ic, em, unit, fmt, scale, hi, src, ramp, desc, note, vals, fixed_dom) in lenses_spec:
        if fmt == "category":
            dom = fixed_dom
        elif fixed_dom is not None:
            dom = fixed_dom
        else:
            dom = percentile_domain(vals, scale == "log")
            desc = desc + DOMAIN_NOTE
        entry = {
            "id": lid,
            "group": grp,
            "name": name,
            "icon": ic,
            "emoji": em,
            "unit": unit,
            "format": fmt,
            "scale": scale,
            "domain": dom,
            "ramp": ramp,
            "higher_is": hi,
            "source": src,
            "description": desc,
            "values": vals,
        }
        if note:
            entry["note"] = note
        if lid == "faith_tradition":
            entry["categories"] = FAITH_CATS
        lenses_out.append(entry)

    lenses_doc = {
        "vintage": "StatBank Denmark 2025–2026 · OpenAlex · Energinet · ESA WorldCover 2021 · Naturskaderådet",
        "groups": GROUPS,
        "lenses": lenses_out,
    }
    write_web("lenses.json", lenses_doc)

    # 4. Build counties.json (all 98 Danish municipalities for the Explorer & Advisors!)
    m_land_sum = {k: [0.0] * len(muni_codes) for k in ("forest", "crop", "pasture", "developed")}
    m_land_cnt = [0] * len(muni_codes)
    for i in range(n):
        if owner[i] < 0:
            continue
        for m in samples[i]:
            if m >= 0:
                m_land_cnt[m] += 1
                for k in m_land_sum:
                    m_land_sum[k][m] += w["pct"][k][i] / 100.0

    fields = [
        {"key": "geoid", "label": "Code", "format": "text", "unit": "", "higher_is": "neutral", "source": "dk_boundaries", "description": "5-digit municipal GEOID (20 + 3-digit StatBank Kommune code)."},
        {"key": "name", "label": "Municipality", "format": "text", "unit": "", "higher_is": "neutral", "source": "dk_boundaries", "description": "Official Danish municipality (Kommune)."},
        {"key": "state", "label": "Province", "format": "text", "unit": "", "higher_is": "neutral", "source": "dk_boundaries", "description": "Statistics Denmark Province (Landsdel) abbreviation."},
        {"key": "population", "label": "Population", "format": "int", "unit": "people", "higher_is": "neutral", "source": "dst_demographics", "description": "Registered population on 1 Jan 2026 (FOLK1A)."},
        {"key": "land_km2", "label": "Land area", "format": "km2", "unit": "km²", "higher_is": "neutral", "source": "dst_demographics", "description": "Official municipal land area in km² (ARE207)."},
        {"key": "density", "label": "Density", "format": "float", "unit": "people / km²", "higher_is": "neutral", "source": "dst_demographics", "description": "Residents per km² of land (FOLK1A ÷ ARE207)."},
        {"key": "income", "label": "Disposable income", "format": "usd", "unit": "DKK / yr", "higher_is": "good", "source": "dst_economy", "description": "Average disposable income per person 15+ in DKK (INDKP101)."},
        {"key": "home_value", "label": "Home value", "format": "usd", "unit": "DKK", "higher_is": "neutral", "source": "dst_economy", "description": "Average residential real estate market value in DKK (EJDFOE1)."},
        {"key": "poverty", "label": "Inequality (Gini)", "format": "pct", "unit": "Gini", "higher_is": "bad", "source": "dst_economy", "description": "Gini coefficient on equivalised disposable income (IFOR41)."},
        {"key": "tax_rate", "label": "Municipal tax %", "format": "float", "unit": "%", "higher_is": "bad", "source": "dst_society", "description": "2026 municipal personal income tax rate (kommuneskat %, PSKAT)."},
        {"key": "church_tax", "label": "Church tax %", "format": "float", "unit": "%", "higher_is": "neutral", "source": "dst_society", "description": "2026 voluntary Folkekirken church tax rate (kirkeskat %, PSKAT)."},
        {"key": "median_age", "label": "Median age", "format": "years", "unit": "years", "higher_is": "neutral", "source": "dst_demographics", "description": "Median age of residents (FOLK1A 2026)."},
        {"key": "first_mother_age", "label": "First-time mothers age", "format": "years", "unit": "years", "higher_is": "neutral", "source": "dst_society", "description": "Average age of first-time mothers in 2025 (FOD111)."},
        {"key": "foreign_born", "label": "Immigrants", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "dst_demographics", "description": "Share of residents who are immigrants born abroad (FOLK1C)."},
        {"key": "bachelors", "label": "Higher education", "format": "pct", "unit": "share 25–69", "higher_is": "good", "source": "dst_demographics", "description": "Adults 25–69 with a bachelor's, master's or PhD degree (HFUDD11)."},
        {"key": "phd_per_1k", "label": "PhD holders / 1K", "format": "float", "unit": "per 1,000 adults", "higher_is": "good", "source": "dst_demographics", "description": "Residents aged 25–69 with a PhD degree per 1,000 adults (HFUDD11 2025)."},
        {"key": "sci_works_per_1k", "label": "Sci papers / 1K", "format": "float", "unit": "works / 1,000", "higher_is": "good", "source": "openalex_dk", "description": "Cumulative OpenAlex scholarly works at local top-200 research institutions per 1,000 residents."},
        {"key": "broadband", "label": "Electric cars (EVs)", "format": "pct", "unit": "share of cars", "higher_is": "good", "source": "dst_transport", "description": "Pure electric vehicles as a share of passenger cars (BIL54, Oct 2026)."},
        {"key": "commute", "label": "Commute distance", "format": "float", "unit": "km", "higher_is": "bad", "source": "dst_economy", "description": "Mean one-way commuting distance in km (AFSTB4)."},
        {"key": "homeownership", "label": "Homeownership", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "dst_economy", "description": "Share of occupied dwellings owned by residents (BOL101)."},
        {"key": "summer_houses", "label": "Summer houses", "format": "pct", "unit": "share of dwellings", "higher_is": "neutral", "source": "dst_society", "description": "Holiday cottages (sommerhuse) as a share of all dwellings (BOL101 2026)."},
        {"key": "library_visits", "label": "Library visits", "format": "float", "unit": "visits / resident", "higher_is": "good", "source": "dst_society", "description": "Annual public library visits per resident in 2025 (BIB2B)."},
        {"key": "voter_turnout", "label": "Voter turnout", "format": "pct", "unit": "2025 election", "higher_is": "good", "source": "dst_society", "description": "Voter turnout in the November 2025 municipal elections (KVRES)."},
        {"key": "uninsured", "label": "Unemployment", "format": "pct", "unit": "share", "higher_is": "bad", "source": "dst_economy", "description": "Full-time unemployed share of labour force (AULP01)."},
        {"key": "green_kw_pc", "label": "Green power / cap", "format": "float", "unit": "kW / resident", "higher_is": "good", "source": "energidata", "description": "Installed wind + solar PV capacity in kW per resident (Energinet 2026)."},
        {"key": "forest", "label": "Forest", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "worldcover", "description": "Tree cover share (ESA WorldCover 2021)."},
        {"key": "crop", "label": "Farmland", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "worldcover", "description": "Cropland share (ESA WorldCover 2021)."},
        {"key": "pasture", "label": "Pasture", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "worldcover", "description": "Pasture & meadow share (ESA WorldCover 2021)."},
        {"key": "developed", "label": "Built-up", "format": "pct", "unit": "share", "higher_is": "neutral", "source": "worldcover", "description": "Urban / built-up share (ESA WorldCover 2021)."},
        {"key": "cbsa", "label": "City ID", "format": "text", "unit": "", "higher_is": "neutral", "source": "dk_boundaries", "description": "Parent city id in cities.json."},
        {"key": "cell", "label": "Cell", "format": "int", "unit": "", "higher_is": "neutral", "source": "dk_boundaries", "description": "Representative Danish land cell index."},
        {"key": "faith", "label": "Folkekirken %", "format": "float", "unit": "per 100 residents", "higher_is": "neutral", "source": "dst_demographics", "description": "Members of Folkekirken per 100 residents (KM6 2026)."},
        {"key": "faith_tradition", "label": "Church tier", "format": "text", "unit": "", "higher_is": "neutral", "source": "dst_demographics", "description": "Folkekirken membership tier (KM6 2026)."},
        {"key": "amenities", "label": "Wellbeing index", "format": "float", "unit": "index", "higher_is": "good", "source": "dst_demographics", "description": "Composite index (100 = average kommune) from life expectancy (HISBK) & safety (STRAF11)."},
        {"key": "life_exp", "label": "Life expectancy", "format": "years", "unit": "years", "higher_is": "good", "source": "dst_demographics", "description": "Life expectancy at birth, 2021–2025 (HISBK)."},
        {"key": "crime_rate", "label": "Crime rate", "format": "float", "unit": "per 1,000", "higher_is": "bad", "source": "dst_society", "description": "Reported Penal Code offences per 1,000 residents, 2025 (STRAF11)."},
        {"key": "violent_crime", "label": "Violent crime", "format": "float", "unit": "per 1,000", "higher_is": "bad", "source": "dst_society", "description": "Reported violent offences per 1,000 residents, 2025 (STRAF11)."},
        {"key": "bike_theft", "label": "Bicycle theft", "format": "float", "unit": "per 1,000", "higher_is": "bad", "source": "dst_society", "description": "Reported bicycle thefts per 1,000 residents, 2025 (STRAF11)."},
        {"key": "burglary_rate", "label": "Burglaries", "format": "float", "unit": "per 1,000", "higher_is": "bad", "source": "dst_society", "description": "Reported residential burglaries per 1,000 residents, 2025 (STRAF11)."},
        {"key": "fraud_rate", "label": "Fraud rate", "format": "float", "unit": "per 1,000", "higher_is": "bad", "source": "dst_society", "description": "Reported fraud & cyber-scam offences per 1,000 residents, 2025 (STRAF11)."},
        {"key": "disasters", "label": "Stormflod events", "format": "int", "unit": "events", "higher_is": "bad", "source": "dk_sites", "description": "Major Naturskaderådet storm surges & extreme windstorms affecting this municipality (1999–2025)."},
    ]
    columns = [f["key"] for f in fields]
    rows = []
    for idx, code in enumerate(muni_codes):
        pfips, mname, town, lon, lat = MUNICIPALITIES[code]
        abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
        x, y = proj(lon, lat)
        rep_cell = nearest_land(grid, owner, x, y)
        cnt = m_land_cnt[idx]
        rows.append(
            [
                geoid_of(code),
                f"{mname} Kommune",
                abbr,
                m_pop[idx],
                m_area[idx],
                m_vals["density"][idx],
                m_vals["income"][idx],
                m_vals["home_value"][idx],
                m_vals["poverty"][idx],
                m_vals["tax_rate"][idx],
                m_vals["church_tax"][idx],
                m_vals["median_age"][idx],
                m_vals["first_mother_age"][idx],
                m_vals["foreign_born"][idx],
                m_vals["bachelors"][idx],
                m_vals["phd_per_1k"][idx],
                m_vals["sci_works_per_1k"][idx],
                m_vals["broadband"][idx],
                m_vals["commute"][idx],
                m_vals["homeownership"][idx],
                m_vals["summer_houses"][idx],
                m_vals["library_visits"][idx],
                m_vals["voter_turnout"][idx],
                m_vals["uninsured"][idx],
                m_vals["green_kw_pc"][idx],
                round(m_land_sum["forest"][idx] / cnt, 3) if cnt else None,
                round(m_land_sum["crop"][idx] / cnt, 3) if cnt else None,
                round(m_land_sum["pasture"][idx] / cnt, 3) if cnt else None,
                round(m_land_sum["developed"][idx] / cnt, 3) if cnt else None,
                city_id_of(code),
                rep_cell,
                m_vals["faith"][idx],
                m_vals["faith_tradition"][idx],
                m_vals["amenities"][idx],
                m_vals["life_exp"][idx],
                m_vals["crime_rate"][idx],
                m_vals["violent_crime"][idx],
                m_vals["bike_theft"][idx],
                m_vals["burglary_rate"][idx],
                m_vals["fraud_rate"][idx],
                m_vals["disasters"][idx],
            ]
        )

    counties_doc = {
        "vintage": "StatBank Denmark 2025–2026 · OpenAlex · Energinet (98 Kommuner)",
        "fields": fields,
        "columns": columns,
        "rows": rows,
    }
    write_web("counties.json", counties_doc)
    print(f"    {len(lenses_out)} lenses · {len(rows)} municipalities × {len(columns)} columns")
