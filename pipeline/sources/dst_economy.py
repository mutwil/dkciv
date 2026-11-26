"""StatBank Denmark economy, GDP, income, inequality, housing, workforce, commuting & industry specialisation:
  - NRHP: Regional GDP (current prices, mill. DKK) for Denmark & all 11 Provinces (2025)
  - NRBP10: Regional GVA by 10 industry sectors for Denmark & all 11 Provinces (2025)
  - INDKP101: Disposable & pre-tax income by municipality (2025)
  - IFOR41: Gini coefficient & inequality by municipality (2025)
  - EJDFOE1: Real estate market value (one-family houses & flats) by municipality (2025)
  - BOL101: Dwellings & homeownership tenure by municipality (2026)
  - AULP01: Unemployment rate (% of labour force) by municipality (2025)
  - PEND102: Employed by municipality × 10 DB25 industry groups (resident NAT & workplace DAG, 2025)
  - AFSTB3 & AFSTB4: Commuting distance & socioeconomic status (managers/upper/medium/basic/self-emp, 2025)
  - GF12: Detailed industry enterprise specialisation (selected DB07 sub-industries) by municipality (2024)
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCES
from ..core.source import Source, SourceInfo
from ._statbank import fetch_statbank, parse_num, read_statbank_csv

MUNI_ALL = ["000"] + sorted(MUNICIPALITIES)
PROV_ALL = ["000"] + [p["fips"] for p in PROVINCES]

# Curated detailed DB07 5-digit/letter industry codes in GF12 that power rich Danish District specialities
# (Pharma/Novo Nordisk in Kalundborg/Gladsaxe, Shipping/Maersk in København/Svendborg, Offshore/Wind in Esbjerg/Ringkøbing,
#  Aviation/Toys in Billund, Tech/Software/R&D in København/Lyngby/Aarhus, Finance, Agriculture/Food, Tourism/Hotels, Arts).
GF12_SPECIALTIES = [
    "TOT",
    "01000",  # Agriculture & horticulture
    "03000",  # Fishing & aquaculture
    "06000",  # Extraction of crude petroleum & natural gas
    "10000",  # Manufacture of food products
    "21000",  # Manufacture of pharmaceuticals (Novo Nordisk, Lundbeck, LEO!)
    "26000",  # Computers, electronic & optical products
    "28000",  # Machinery & wind turbines (Vestas, Grundfos, Danfoss!)
    "30000",  # Other transport equipment (shipbuilding, rail)
    "32000",  # Other manufacturing (toys/LEGO, medical devices!)
    "35000",  # Electricity, gas, steam & air conditioning supply
    "41000",  # Construction of buildings
    "50000",  # Water transport (shipping lines!)
    "51000",  # Air transport
    "52000",  # Warehousing & support activities for transportation (ports/airports/logistics)
    "55000",  # Accommodation (hotels & holiday resorts)
    "59000",  # Motion picture, video, TV & music publishing
    "62000",  # Computer programming, consultancy & IT services
    "64000",  # Financial service activities
    "65000",  # Insurance & pension funding
    "72000",  # Scientific research & development
    "84000",  # Public administration & defence
    "85000",  # Education
    "90000",  # Creative, arts & entertainment activities
    "93000",  # Sports activities, amusement & recreation (Tivoli, Legoland!)
]


class DstEconomy(Source):
    info = SourceInfo(
        id="dst_economy",
        title="StatBank Denmark: Regional GDP, Income, Real Estate, Jobs & Industry Specialisation",
        publisher="Statistics Denmark (Danmarks Statistik)",
        homepage="https://www.statbank.dk/",
        license="Statistics Denmark Open Data (CC BY 4.0)",
        description="Official economic & labour statistics: Regional GDP and GVA by industry (NRHP, NRBP10), "
        "disposable & pre-tax personal income (INDKP101), Gini inequality (IFOR41), real estate market values "
        "(EJDFOE1), housing tenure (BOL101), unemployment (AULP01), resident & workplace jobs by industry "
        "(PEND102), socioeconomic status & commuting distance (AFSTB3, AFSTB4), and detailed enterprise "
        "specialisation (GF12).",
        used_for=[
            "Gold yield (GDP) & GDP by industry",
            "Food, Production, Science & Culture job yields",
            "Income, home value, inequality, homeownership & commute lenses",
            "City View districts, workforce & citizen occupation/commute rows",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        fetch_statbank(
            self, "NRHP",
            {"OMRÅDE": PROV_ALL, "TRANSAKT": ["B1GQD", "B1GD"], "PRISENHED": ["V_T"], "Tid": ["2024", "2025"]},
            "nrhp_gdp.csv", force=force,
        )
        fetch_statbank(
            self, "NRBP10",
            {"OMRÅDE": PROV_ALL, "TRANSAKT": ["B1GD"], "BRANCHE": ["*"], "PRISENHED": ["V_T"], "Tid": ["2024", "2025"]},
            "nrbp10_gva.csv", force=force,
        )
        fetch_statbank(
            self, "INDKP101",
            {
                "OMRÅDE": MUNI_ALL + [p["fips"] for p in PROVINCES],
                "ENHED": ["101", "110", "116"],
                "KOEN": ["MOK"],
                "INDKOMSTTYPE": ["100", "105", "115", "275"],
                "Tid": ["2024", "2025"],
            },
            "indkp101_income.csv", force=force,
        )
        fetch_statbank(
            self, "IFOR41",
            {"ULLIG": ["70", "72"], "KOMMUNEDK": MUNI_ALL, "Tid": ["2024", "2025"]},
            "ifor41_gini.csv", force=force,
        )
        fetch_statbank(
            self, "EJDFOE1",
            {
                "VAERDI": ["100"],
                "BOPKOM": MUNI_ALL,
                "ENHED": ["100", "120"],
                "EJENTYP": ["A", "B", "T"],
                "Tid": ["2024", "2025"],
            },
            "ejdfoe1_homevalue.csv", force=force,
        )
        fetch_statbank(
            self, "BOL101",
            {
                "OMRÅDE": MUNI_ALL + [p["fips"] for p in PROVINCES],
                "BEBO": ["1000"],
                "UDLFORH": ["EJ", "LEJ"],
                "Tid": ["2026"],
            },
            "bol101_tenure.csv", force=force,
        )
        fetch_statbank(
            self, "AULP01",
            {
                "OMRÅDE": MUNI_ALL + [p["fips"] for p in PROVINCES],
                "ALDER": ["TOT"],
                "KØN": ["TOT"],
                "Tid": ["2024", "2025"],
            },
            "aulp01_unemp.csv", force=force,
        )
        fetch_statbank(
            self, "PEND102",
            {
                "REGI07A": sorted(MUNICIPALITIES),
                "BRANCHEDB25": ["*"],
                "PENDLING": ["NAT", "DAG"],
                "KØN": ["00"],
                "Tid": ["2025"],
            },
            "pend102_jobs.csv", force=force,
        )
        fetch_statbank(
            self, "AFSTB4",
            {
                "BOPOMR": MUNI_ALL + [p["fips"] for p in PROVINCES],
                "SOCIO": ["02"],
                "KØN": ["TOT"],
                "Tid": ["2025"],
            },
            "afstb4_commute_km.csv", force=force,
        )
        fetch_statbank(
            self, "AFSTB3",
            {
                "BOPOMR": MUNI_ALL + [p["fips"] for p in PROVINCES],
                "SOCIO": ["05", "10", "15", "20", "25", "30", "35", "40"],
                "KOEN": ["TOT"],
                "PENDAFST": ["000", "010", "020", "030", "040", "045", "050", "060", "070"],
                "Tid": ["2025"],
            },
            "afstb3_socio_commute.csv", force=force,
        )
        fetch_statbank(
            self, "GF12",
            {
                "KOMK": MUNI_ALL,
                "BRANCHEDB0710TIL127": ["*"],
                "Tid": ["2024"],
            },
            "gf12_specialties.csv", force=force,
        )

    def process(self) -> dict:
        # 1. Regional GDP (NRHP) — values are mill. DKK -> store as full DKK
        gdp_by_prov: dict[str, float] = {}
        gdp_rows = read_statbank_csv(self.raw_dir / "nrhp_gdp.csv")
        gdp_year = max((int(r["Tid"]) for r in gdp_rows if r["TRANSAKT"].strip() == "B1GQD" and parse_num(r["INDHOLD"])), default=2025)
        for r in gdp_rows:
            if int(r["Tid"]) != gdp_year or r["TRANSAKT"].strip() != "B1GQD":
                continue
            v = parse_num(r["INDHOLD"])
            if v is not None:
                gdp_by_prov[r["OMRÅDE"].strip()] = round(v * 1e6)

        # 2. Regional GVA by 10 industries (NRBP10) — mill. DKK -> full DKK
        gva_by_prov: dict[str, dict[str, float]] = defaultdict(dict)
        gva_rows = read_statbank_csv(self.raw_dir / "nrbp10_gva.csv")
        gva_year = max((int(r["Tid"]) for r in gva_rows if parse_num(r["INDHOLD"])), default=2025)
        for r in gva_rows:
            if int(r["Tid"]) != gva_year:
                continue
            v = parse_num(r["INDHOLD"])
            if v is not None:
                gva_by_prov[r["OMRÅDE"].strip()][r["BRANCHE"].strip()] = round(v * 1e6)

        # 3. Income (INDKP101) — prefer 2025, fall back to 2024
        inc_raw: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
        for r in read_statbank_csv(self.raw_dir / "indkp101_income.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            key = f"{r['ENHED'].strip()}_{r['INDKOMSTTYPE'].strip()}"
            inc_raw[r["OMRÅDE"].strip()][r["Tid"].strip()][key] = v
        income = {}
        for code, yrs in inc_raw.items():
            d = yrs.get("2025") or yrs.get("2024") or {}
            income[code] = {
                "disposable_avg": round(d["116_100"]) if "116_100" in d else None,
                "pretax_avg": round(d["116_105"]) if "116_105" in d else None,
                "equiv_disposable_avg": round(d["116_275"]) if "116_275" in d else None,
                "wage_sum_k": round(d["110_115"]) if "110_115" in d else None,
                "people_income": round(d["101_100"]) if "101_100" in d else None,
            }

        # 4. Inequality (IFOR41) — Gini (0..100 in StatBank -> 0..1 fraction)
        gini_raw: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
        for r in read_statbank_csv(self.raw_dir / "ifor41_gini.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                gini_raw[r["KOMMUNEDK"].strip()][r["Tid"].strip()][r["ULLIG"].strip()] = v
        gini = {}
        for code, yrs in gini_raw.items():
            d = yrs.get("2025") or yrs.get("2024") or {}
            gini[code] = {
                "gini": round(d["70"] / 100.0, 4) if "70" in d else None,
                "s80_s20": round(d["72"], 2) if "72" in d else None,
            }

        # 5. Real estate market value (EJDFOE1) — average DKK for one-family houses (A) & flats (B)
        hv_raw: dict[str, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
        for r in read_statbank_csv(self.raw_dir / "ejdfoe1_homevalue.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                hv_raw[r["BOPKOM"].strip()][r["Tid"].strip()][f"{r['EJENTYP'].strip()}_{r['ENHED'].strip()}"] = v
        home_value = {}
        for code, yrs in hv_raw.items():
            d = yrs.get("2025") or yrs.get("2024") or {}
            # Weighted average of one-family houses (A) and flats (B) if both exist, else A or T
            n_a, p_a = d.get("A_100", 0), d.get("A_120")
            n_b, p_b = d.get("B_100", 0), d.get("B_120")
            if p_a and p_b and (n_a + n_b) > 0:
                avg_res = (n_a * p_a + n_b * p_b) / (n_a + n_b)
            else:
                avg_res = p_a or p_b or d.get("T_120")
            home_value[code] = {
                "house_avg": round(p_a) if p_a else None,
                "flat_avg": round(p_b) if p_b else None,
                "residential_avg": round(avg_res) if avg_res else None,
            }

        # 6. Dwellings & homeownership (BOL101)
        bol_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "bol101_tenure.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                bol_raw[r["OMRÅDE"].strip()][r["UDLFORH"].strip()] += int(round(v))
        homeownership = {}
        for code, d in bol_raw.items():
            ej, lej = d.get("EJ", 0), d.get("LEJ", 0)
            tot = ej + lej
            homeownership[code] = {
                "owner": ej,
                "renter": lej,
                "total": tot,
                "share": round(ej / tot, 4) if tot > 0 else None,
            }

        # 7. Unemployment rate (AULP01 — pct in StatBank -> 0..1 fraction)
        unemp_raw: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "aulp01_unemp.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                unemp_raw[r["OMRÅDE"].strip()][r["Tid"].strip()] = v / 100.0
        unemployment = {
            code: round(yrs.get("2025", yrs.get("2024")), 4)
            for code, yrs in unemp_raw.items()
            if "2025" in yrs or "2024" in yrs
        }

        # 8. Jobs by industry: resident (NAT) and workplace (DAG) from PEND102
        jobs_nat: dict[str, dict[str, int]] = defaultdict(dict)
        jobs_dag: dict[str, dict[str, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "pend102_jobs.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            code = r["REGI07A"].strip()
            br = r["BRANCHEDB25"].strip()
            p = r["PENDLING"].strip()
            if p == "NAT":
                jobs_nat[code][br] = int(round(v))
            elif p == "DAG":
                jobs_dag[code][br] = int(round(v))

        # 9. Commuting distance (AFSTB4, km) & Socioeconomic + Distance buckets (AFSTB3)
        commute_km = {}
        for r in read_statbank_csv(self.raw_dir / "afstb4_commute_km.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                commute_km[r["BOPOMR"].strip()] = round(v, 1)

        socio_by: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        dist_by: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "afstb3_socio_commute.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            code = r["BOPOMR"].strip()
            soc = r["SOCIO"].strip()
            dist = r["PENDAFST"].strip()
            if dist == "000":
                socio_by[code][soc] += int(round(v))
            else:
                dist_by[code][dist] += int(round(v))

        # 10. Detailed industry enterprise counts (GF12) — aggregate 6-digit DB07 codes into our 2-digit/5-digit specialty keys
        gf12: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        want_prefixes = {s[:2]: s for s in GF12_SPECIALTIES if s != "TOT"}
        for r in read_statbank_csv(self.raw_dir / "gf12_specialties.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            br = r["BRANCHEDB0710TIL127"].strip()
            k = r["KOMK"].strip()
            if br == "TOT":
                gf12[k]["TOT"] = int(round(v))
            elif len(br) == 6 and br.isdigit() and br[:2] in want_prefixes:
                gf12[k][want_prefixes[br[:2]]] += int(round(v))
        gf12 = {k: dict(d) for k, d in gf12.items()}

        print(
            f"    GDP {gdp_year} DK={gdp_by_prov.get('000', 0)/1e12:.2f}T DKK · "
            f"{len(income)} income · {len(home_value)} homeval · {len(jobs_nat)} PEND102 · {len(gf12)} GF12"
        )
        return {
            "vintage": f"StatBank Denmark {gdp_year}–2026 (NRHP, NRBP10, INDKP101, IFOR41, EJDFOE1, BOL101, AULP01, PEND102, AFSTB3/4, GF12)",
            "_files": [
                "nrhp_gdp.csv", "nrbp10_gva.csv", "indkp101_income.csv", "ifor41_gini.csv",
                "ejdfoe1_homevalue.csv", "bol101_tenure.csv", "aulp01_unemp.csv",
                "pend102_jobs.csv", "afstb4_commute_km.csv", "afstb3_socio_commute.csv", "gf12_specialties.csv",
            ],
            "gdp_year": gdp_year,
            "gdp_by_prov": gdp_by_prov,
            "gva_by_prov": dict(gva_by_prov),
            "income": income,
            "gini": gini,
            "home_value": home_value,
            "homeownership": homeownership,
            "unemployment": unemployment,
            "jobs_nat": dict(jobs_nat),
            "jobs_dag": dict(jobs_dag),
            "commute_km": commute_km,
            "socio": {k: dict(v) for k, v in socio_by.items()},
            "commute_dist": {k: dict(v) for k, v in dist_by.items()},
            "gf12": dict(gf12),
        }
