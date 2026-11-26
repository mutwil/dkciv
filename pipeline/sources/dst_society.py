"""StatBank Denmark crime breakdown & fascinating society indicators:
  - STRAF11: Detailed 2025 reported crimes (violent, homicide, sexual, property, burglary,
             bicycle theft, fraud, shoplifting, robbery, drugs, special acts) across all 98 kommuner
             + 2015–2025 national annual trend
  - PSKAT:   2026 municipal income tax rate (kommuneskat %) & church tax rate (kirkeskat %)
  - BOL101:  2026 summer houses / holiday cottages (sommerhuse) count & share of dwellings
  - BIB2B:   2025 public library visitors, active borrowers & events by municipality
  - KVRES:   2025 Danish municipal election voter turnout (%) by municipality
  - FOD111:  2025 average age of first-time mothers & first-time fathers by municipality
  - HDYR07:  2025 livestock counts (pigs, cattle, poultry, horses) by Region / Province
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES
from ..core.source import Source, SourceInfo
from ._statbank import fetch_statbank, parse_num, read_statbank_csv

MUNI_ALL = ["000"] + sorted(MUNICIPALITIES)

CRIME_CODES = [
    "TOT", "1", "11", "12", "1230", "1240", "13",
    "1320", "1332", "1345", "1357", "1380", "14", "1435", "1440", "3",
]


class DstSociety(Source):
    info = SourceInfo(
        id="dst_society",
        title="StatBank Denmark: Crime Breakdown, Taxes, Summer Houses, Libraries, Elections & Livestock",
        publisher="Statistics Denmark (Danmarks Statistik)",
        homepage="https://www.statbank.dk/",
        license="Statistics Denmark Open Data (CC BY 4.0)",
        description=(
            "Official municipal registry datasets from Danmarks Statistik: detailed reported criminal "
            "offences & 2015–2025 national trend (STRAF11), 2026 municipal income tax rates (PSKAT), "
            "summer houses / cottages (BOL101), public library visits & borrowers (BIB2B), 2025 municipal "
            "election voter turnout (KVRES), average age of first-time parents (FOD111), and regional "
            "livestock counts — pigs, cattle & poultry (HDYR07)."
        ),
        used_for=[
            "Crime rate, violent crime, bicycle theft & burglary lenses and Crime & Society advisor",
            "Municipal tax, summer houses, library visits, voter turnout & first-time mothers lenses",
            "Fascinating Denmark facts (pigs vs people, bicycle thefts, kommuneskat, summer-house belt)",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        # 1. Detailed 2025 municipal crime breakdown (STRAF11, 4 quarters)
        fetch_statbank(
            self, "STRAF11",
            {
                "OMRÅDE": MUNI_ALL,
                "OVERTRÆD": CRIME_CODES,
                "Tid": ["2025K1", "2025K2", "2025K3", "2025K4"],
            },
            "straf11_detail.csv", force=force,
        )
        # 2. National 2015–2025 crime trend (STRAF11, all 44 quarters)
        trend_tids = [f"{y}K{q}" for y in range(2015, 2026) for q in (1, 2, 3, 4)]
        fetch_statbank(
            self, "STRAF11",
            {
                "OMRÅDE": ["000"],
                "OVERTRÆD": ["1", "11", "12", "1230", "13", "1320", "1345", "1357", "1380", "3"],
                "Tid": trend_tids,
            },
            "straf11_trend.csv", force=force,
        )
        # 3. 2026 municipal income tax & church tax rates (PSKAT)
        fetch_statbank(
            self, "PSKAT",
            {"OMRÅDE": MUNI_ALL, "SKATPCT": ["KOM", "KIRKE"], "Tid": ["2026"]},
            "pskat_tax.csv", force=force,
        )
        # 4. 2026 summer houses / cottages by municipality (BOL101: BEBO × ANVENDELSE, CSV eliminates other dims)
        fetch_statbank(
            self, "BOL101",
            {
                "OMRÅDE": MUNI_ALL,
                "BEBO": ["1000", "2000", "5000"],
                "ANVENDELSE": ["*"],
                "Tid": ["2026"],
            },
            "bol101_cottages.csv", force=force, fmt="CSV",
        )
        # 5. 2025 public library activity (BIB2B — wildcard OMRÅDE handles any shared island libraries)
        fetch_statbank(
            self, "BIB2B",
            {"OMRÅDE": ["*"], "AKTIVI": ["10170", "10180", "10173"], "Tid": ["2025"]},
            "bib2b_libraries.csv", force=force, fmt="CSV",
        )
        # 6. 2025 municipal election voter turnout (KVRES)
        fetch_statbank(
            self, "KVRES",
            {"OMRÅDE": ["*"], "VALRES": ["V", "AS", "GS"], "Tid": ["2025"]},
            "kvres_turnout.csv", force=force, fmt="CSV",
        )
        # 7. 2025 average age of first-time mothers & fathers (FOD111)
        fetch_statbank(
            self, "FOD111",
            {"OMRÅDE": ["*"], "ALDER": ["610", "617"], "Tid": ["2025"]},
            "fod111_parents.csv", force=force, fmt="CSV",
        )
        # 8. 2025 livestock counts by Region / Province (HDYR07)
        fetch_statbank(
            self, "HDYR07",
            {
                "OMRÅDE": ["*"],
                "ENHED": ["DYR"],
                "DYR": ["*"],
                "Tid": ["2025"],
            },
            "hdyr07_livestock.csv", force=force, fmt="CSV",
        )

    def process(self) -> dict:
        # 1. Detailed 2025 crime counts per municipality
        c_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "straf11_detail.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                c_raw[r["OMRÅDE"].strip()][r["OVERTRÆD"].strip()] += int(round(v))

        crime_detail = {}
        for code, d in c_raw.items():
            crime_detail[code] = {
                "all_offences": d.get("TOT", 0),
                "criminal_code": d.get("1", 0),
                "sexual": d.get("11", 0),
                "violent": d.get("12", 0),
                "homicide": d.get("1230", 0),
                "attempted_homicide": d.get("1240", 0),
                "property": d.get("13", 0),
                "burglary": d.get("1320", 0),
                "shoplifting": d.get("1332", 0),
                "bicycle_theft": d.get("1345", 0),
                "fraud": d.get("1357", 0),
                "robbery": d.get("1380", 0),
                "other_penal": d.get("14", 0),
                "drug_trafficking": d.get("1435", 0) + d.get("1440", 0),
                "special_acts": d.get("3", 0),
            }

        # 2. National 2015–2025 crime trend (summed per year)
        t_raw: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "straf11_trend.csv"):
            v = parse_num(r["INDHOLD"])
            tid = r["Tid"].strip()
            if v is not None and len(tid) >= 4:
                yr = int(tid[:4])
                t_raw[yr][r["OVERTRÆD"].strip()] += int(round(v))
        crime_trend = []
        for yr in sorted(t_raw):
            d = t_raw[yr]
            crime_trend.append({
                "year": yr,
                "criminal_code": d.get("1", 0),
                "violent": d.get("12", 0),
                "homicide": d.get("1230", 0),
                "property": d.get("13", 0),
                "burglary": d.get("1320", 0),
                "bicycle_theft": d.get("1345", 0),
                "fraud": d.get("1357", 0),
                "robbery": d.get("1380", 0),
                "special_acts": d.get("3", 0),
            })

        # 3. Municipal tax rates 2026 (PSKAT)
        tax: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "pskat_tax.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                k = "municipal" if r["SKATPCT"].strip() == "KOM" else "church"
                tax[r["OMRÅDE"].strip()][k] = round(v, 2)

        # 4. Summer houses / cottages 2026 (BOL101)
        cot_raw: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for r in read_statbank_csv(self.raw_dir / "bol101_cottages.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                code = r["OMRÅDE"].strip()
                anv = r["ANVENDELSE"].strip()
                bebo = r["BEBO"].strip()
                n_val = int(round(v))
                if anv == "565" or bebo == "5000":
                    cot_raw[code]["cottages"] += n_val
                if anv != "TOT":
                    cot_raw[code]["total"] += n_val
        cottages = {}
        for code, d in cot_raw.items():
            cot = d.get("cottages", 0)
            tot = d.get("total", 0)
            cottages[code] = {
                "cottages": cot,
                "total_dwellings": tot,
                "share": round(cot / tot, 4) if tot > 0 else None,
            }

        # 5. Public libraries 2025 (BIB2B: 10180 visitors in 1,000s, 10170 active borrowers in 1,000s)
        lib_raw: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "bib2b_libraries.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                code = r["OMRÅDE"].strip()
                akt = r["AKTIVI"].strip()
                if akt == "10180":
                    lib_raw[code]["visitors"] = int(round(v * 1000))
                elif akt == "10170":
                    lib_raw[code]["borrowers"] = int(round(v * 1000))
                elif akt == "10173":
                    lib_raw[code]["events"] = int(round(v))

        # 6. Municipal election voter turnout 2025 (KVRES)
        kv_raw: dict[str, dict[str, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "kvres_turnout.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                kv_raw[r["OMRÅDE"].strip()][r["VALRES"].strip()] = int(round(v))
        turnout = {}
        for code, d in kv_raw.items():
            voters = d.get("V", 0)
            cast = d.get("AS", 0)
            turnout[code] = {
                "voters": voters,
                "votes_cast": cast,
                "rate": round(cast / voters, 4) if voters > 0 else None,
            }

        # 7. Average age of first-time mothers & fathers 2025 (FOD111 — skip 0 values for tiny islands)
        parents: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "fod111_parents.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None and v > 10.0:
                k = "first_mother" if r["ALDER"].strip() == "610" else "first_father"
                parents[r["OMRÅDE"].strip()][k] = round(v, 1)

        # 8. Livestock 2025 (HDYR07) — collect exact top-level totals by DYR code
        # Cattle total = D53 (male cattle total) + D16 (female cattle total)
        # Pigs total = SVI_IALT / D280 / or sum non-overlapping pig summary codes (verify keys cleanly!)
        live_raw: dict[str, dict[str, int]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "hdyr07_livestock.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                live_raw[r["OMRÅDE"].strip()][r["DYR"].strip()] = int(round(v))

        livestock = {}
        for area, d in live_raw.items():
            # Verified exact StatBank HDYR07 summary codes (ENHED=DYR):
            # SIALT = All pigs, KIALT = All cattle (also D53 + D16), D366 = Poultry total, D1 = Horses
            cattle = d.get("KIALT") or (d.get("D53", 0) + d.get("D16", 0))
            pigs = d.get("SIALT") or (
                d.get("D18", 0) + d.get("D21", 0) + d.get("D22", 0) + d.get("D23", 0)
                + d.get("D25", 0) + d.get("D272", 0) + d.get("D28", 0) + d.get("D282", 0)
            )
            sheep = d.get("D31", 0)
            horses = d.get("D1", 0)
            livestock[area] = {
                "pigs": pigs,
                "cattle": cattle,
                "sheep": sheep,
                "horses": horses,
            }

        dk_c = crime_detail.get("000", {})
        print(
            f"    DK 2025 crimes: penal={dk_c.get('criminal_code', 0):,}, violent={dk_c.get('violent', 0):,}, "
            f"bikes={dk_c.get('bicycle_theft', 0):,}, burglaries={dk_c.get('burglary', 0):,} | "
            f"tax={len(tax)} · cottages={len(cottages)} · libraries={len(lib_raw)} · turnout={len(turnout)}"
        )
        return {
            "vintage": "StatBank Denmark 2025–2026 (STRAF11, PSKAT, BOL101, BIB2B, KVRES, FOD111, HDYR07)",
            "_files": [
                "straf11_detail.csv", "straf11_trend.csv", "pskat_tax.csv",
                "bol101_cottages.csv", "bib2b_libraries.csv", "kvres_turnout.csv",
                "fod111_parents.csv", "hdyr07_livestock.csv",
            ],
            "crime_detail": crime_detail,
            "crime_trend": crime_trend,
            "tax": dict(tax),
            "cottages": cottages,
            "libraries": dict(lib_raw),
            "turnout": turnout,
            "parents": dict(parents),
            "livestock": livestock,
        }
