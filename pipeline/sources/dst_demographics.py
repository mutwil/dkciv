"""StatBank Denmark demographics, education, faith, life expectancy, crime & land area:
  - FOLK1A: Population (2021..2026) & single-year ages by municipality
  - FOLK1C: Ancestry & immigrants (foreign-born) by municipality
  - ARE207: Official land area (km²) by municipality
  - AREALDK2: Official Danish land cover breakdown by municipality
  - HFUDD11: Highest completed education (25–69 yrs) by municipality
  - KM6: Folkekirken (Church of Denmark) membership by municipality
  - HISBK: Life expectancy at birth (2021:2025) by municipality
  - STRAF11: Reported criminal offences (2025) by municipality
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES
from ..core.source import Source, SourceInfo
from ._statbank import fetch_statbank, parse_num, read_statbank_csv

MUNI_ALL = ["000"] + sorted(MUNICIPALITIES)


class DstDemographics(Source):
    info = SourceInfo(
        id="dst_demographics",
        title="StatBank Denmark: Population, Ancestry, Education, Church, Health & Crime",
        publisher="Statistics Denmark (Danmarks Statistik)",
        homepage="https://www.statbank.dk/",
        license="Statistics Denmark Open Data (CC BY 4.0)",
        description="Official municipal registry statistics from Danmarks Statistik: population time series and "
        "age structure (FOLK1A), ancestry/foreign-born (FOLK1C), land area (ARE207), land cover (AREALDK2), "
        "educational attainment (HFUDD11), National Church membership (KM6), life expectancy (HISBK) and "
        "reported criminal offences (STRAF11).",
        used_for=[
            "Population, growth & population sparklines",
            "Age, foreign-born, degrees, faith, life expectancy & safety lenses",
            "Citizens generations, education & origins rows",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        # 1. Population series 2020..2026 (Q1 each year) + latest 2026Q4 total
        fetch_statbank(
            self, "FOLK1A",
            {
                "OMRÅDE": MUNI_ALL,
                "KØN": ["TOT"],
                "ALDER": ["IALT"],
                "CIVILSTAND": ["TOT"],
                "Tid": ["2020K1", "2021K1", "2022K1", "2023K1", "2024K1", "2025K1", "2026K1"],
            },
            "folk1a_pop_series.csv", force=force,
        )
        # 2. Age distribution 2026K1 (single years 0..100+ for exact median age & generations)
        ages = [str(a) for a in range(0, 100)] + ["100", "101", "102", "103", "104", "105"]
        fetch_statbank(
            self, "FOLK1A",
            {
                "OMRÅDE": MUNI_ALL,
                "KØN": ["TOT"],
                "ALDER": ["*"],
                "CIVILSTAND": ["TOT"],
                "Tid": ["2026K1"],
            },
            "folk1a_ages.csv", force=force,
        )
        # 3. Ancestry / foreign-born (FOLK1C 2026K1)
        fetch_statbank(
            self, "FOLK1C",
            {
                "OMRÅDE": MUNI_ALL,
                "KØN": ["TOT"],
                "ALDER": ["IALT"],
                "HERKOMST": ["TOT", "5", "4", "3"],
                "IELAND": ["0000"],
                "Tid": ["2026K1"],
            },
            "folk1c_ancestry.csv", force=force,
        )
        # 4. Land area (ARE207 2026)
        fetch_statbank(
            self, "ARE207",
            {"OMRÅDE": MUNI_ALL, "Tid": ["2026"]},
            "are207_area.csv", force=force,
        )
        # 5. Official municipal land cover (AREALDK2 2024)
        fetch_statbank(
            self, "AREALDK2",
            {"ARE1": ["*"], "OMRÅDE": ["95"] + sorted(MUNICIPALITIES), "ENHED": ["8140"], "Tid": ["2024"]},
            "arealdk2_landcover.csv", force=force,
        )
        # 6. Education attainment ages 25-69 (HFUDD11 2025)
        fetch_statbank(
            self, "HFUDD11",
            {
                "BOPOMR": MUNI_ALL,
                "HERKOMST": ["TOT"],
                "HFUDD": ["TOT", "H10", "H20", "H30", "H35", "H40", "H50", "H60", "H70", "H80", "H90"],
                "ALDER": ["25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64", "65-69"],
                "KØN": ["TOT"],
                "Tid": ["2025"],
            },
            "hfudd11_edu.csv", force=force,
        )
        # 7. Folkekirken membership (KM6 2026)
        fetch_statbank(
            self, "KM6",
            {
                "KOMK": sorted(MUNICIPALITIES),
                "KØN": ["1", "2"],
                "ALDER": ["*"],
                "FKMED": ["F", "U"],
                "Tid": ["2026"],
            },
            "km6_church.csv", force=force,
        )
        # 8. Life expectancy at birth (HISBK 2021:2025)
        fetch_statbank(
            self, "HISBK",
            {"OMRÅDE": MUNI_ALL, "KØN": ["TOT"], "Tid": ["2021:2025"]},
            "hisbk_lifeexp.csv", force=force,
        )
        # 9. Reported criminal offences (STRAF11, all 4 quarters of 2025)
        fetch_statbank(
            self, "STRAF11",
            {
                "OMRÅDE": MUNI_ALL,
                "OVERTRÆD": ["TOT", "1"],
                "Tid": ["2025K1", "2025K2", "2025K3", "2025K4"],
            },
            "straf11_crime.csv", force=force,
        )

    def process(self) -> dict:
        # 1. Pop series
        pop_series: dict[str, dict[str, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "folk1a_pop_series.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            yr = r["Tid"].strip()[:4]
            pop_series[r["OMRÅDE"].strip()][yr] = int(round(v))

        # 2. Age distribution & median age
        age_counts: dict[str, dict[int, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "folk1a_ages.csv"):
            a_str = r["ALDER"].strip()
            if not a_str.isdigit():
                continue
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            age_counts[r["OMRÅDE"].strip()][int(a_str)] = int(round(v))

        ages_out = {}
        for code, hist in age_counts.items():
            tot = sum(hist.values())
            if tot <= 0:
                continue
            # Exact median from single-year age histogram
            half = tot / 2.0
            cum = 0
            med = 40.0
            for a in sorted(hist):
                c = hist[a]
                if cum + c >= half:
                    med = a + (half - cum) / max(c, 1)
                    break
                cum += c
            child = sum(v for a, v in hist.items() if a < 18)
            young = sum(v for a, v in hist.items() if 18 <= a <= 34)
            midlife = sum(v for a, v in hist.items() if 35 <= a <= 64)
            elder = sum(v for a, v in hist.items() if a >= 65)
            ages_out[code] = {
                "total": tot,
                "median": round(med, 1),
                "child": child,
                "young": young,
                "midlife": midlife,
                "elder": elder,
            }

        # 3. Ancestry (FOLK1C)
        anc_raw: dict[str, dict[str, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "folk1c_ancestry.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                anc_raw[r["OMRÅDE"].strip()][r["HERKOMST"].strip()] = int(round(v))
        ancestry = {}
        for code, d in anc_raw.items():
            tot = d.get("TOT", 0)
            danish = d.get("5", 0)
            imm = d.get("4", 0)
            desc = d.get("3", 0)
            ancestry[code] = {
                "total": tot,
                "danish_origin": danish,
                "immigrants": imm,
                "descendants": desc,
                "foreign_born_share": round(imm / tot, 4) if tot > 0 else None,
            }

        # 4. Land area (ARE207)
        area_km2 = {}
        for r in read_statbank_csv(self.raw_dir / "are207_area.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                area_km2[r["OMRÅDE"].strip()] = round(v, 2)

        # 5. Official land cover shares (AREALDK2)
        landcover: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "arealdk2_landcover.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                landcover[r["OMRÅDE"].strip()][r["ARE1"].strip()] = round(v / 100.0, 4)

        # 6. Education (HFUDD11 ages 25-69)
        edu_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "hfudd11_edu.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                edu_raw[r["BOPOMR"].strip()][r["HFUDD"].strip()] += int(round(v))
        education = {}
        for code, d in edu_raw.items():
            # H10 primary, H20 upper secondary, H30/H35 vocational, H40 short higher,
            # H50/H60 bachelors (medium higher + academic bachelor), H70/H80 masters & PhD
            primary = d.get("H10", 0)
            hs = d.get("H20", 0)
            voc = d.get("H30", 0) + d.get("H35", 0) + d.get("H40", 0)
            bach = d.get("H50", 0) + d.get("H60", 0)
            grad = d.get("H70", 0) + d.get("H80", 0)
            phd = d.get("H80", 0)
            known = primary + hs + voc + bach + grad
            education[code] = {
                "total": known,
                "less_than_hs": primary,
                "high_school": hs,
                "some_college": voc,
                "bachelors": bach,
                "graduate": grad,
                "phd": phd,
                "phd_per_1k": round(1000.0 * phd / known, 1) if known > 0 else None,
                "bachelors_plus": round((bach + grad) / known, 4) if known > 0 else None,
            }

        # 7. Church of Denmark membership (KM6)
        church_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "km6_church.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                church_raw[r["KOMK"].strip()][r["FKMED"].strip()] += int(round(v))
        church = {}
        tot_f, tot_u = 0, 0
        for code, d in church_raw.items():
            f, u = d.get("F", 0), d.get("U", 0)
            tot_f += f
            tot_u += u
            church[code] = {
                "members": f,
                "non_members": u,
                "total": f + u,
                "pct": round(100.0 * f / (f + u), 1) if (f + u) > 0 else None,
            }
        church["000"] = {
            "members": tot_f,
            "non_members": tot_u,
            "total": tot_f + tot_u,
            "pct": round(100.0 * tot_f / (tot_f + tot_u), 1) if (tot_f + tot_u) > 0 else None,
        }

        # 8. Life expectancy (HISBK)
        life_exp = {}
        for r in read_statbank_csv(self.raw_dir / "hisbk_lifeexp.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                life_exp[r["OMRÅDE"].strip()] = round(v, 2)

        # 9. Reported crimes (STRAF11, annual sum of 4 quarters 2025)
        crime_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "straf11_crime.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                crime_raw[r["OMRÅDE"].strip()][r["OVERTRÆD"].strip()] += int(round(v))
        crime = {
            code: {"total": d.get("TOT", 0), "criminal_code": d.get("1", 0)}
            for code, d in crime_raw.items()
        }

        dk_pop = pop_series.get("000", {}).get("2026")
        print(
            f"    Denmark pop 2026={dk_pop:,} · {len(area_km2)} areas · {len(education)} edu · "
            f"{len(church)} church · {len(life_exp)} life-exp · {len(crime)} crime"
        )
        return {
            "vintage": "StatBank Denmark 2025–2026 (FOLK1A, FOLK1C, ARE207, HFUDD11, KM6, HISBK, STRAF11)",
            "_files": [
                "folk1a_pop_series.csv", "folk1a_ages.csv", "folk1c_ancestry.csv",
                "are207_area.csv", "arealdk2_landcover.csv", "hfudd11_edu.csv",
                "km6_church.csv", "hisbk_lifeexp.csv", "straf11_crime.csv",
            ],
            "year": 2026,
            "pop_series": dict(pop_series),
            "ages": ages_out,
            "ancestry": ancestry,
            "area_km2": area_km2,
            "landcover": dict(landcover),
            "education": education,
            "church": church,
            "life_exp": life_exp,
            "crime": crime,
        }
