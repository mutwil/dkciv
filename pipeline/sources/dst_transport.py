"""Danish transport & freight statistics from StatBank Denmark:
  - SKIB421: Seaport cargo throughput (tonnes) across Danish commercial ports
  - SKIB481: Domestic maritime freight flows between Denmark's 11 Provinces
  - FLYV31 & FLYV41: Passengers and air cargo at all manned Danish airports
  - NVG23: Domestic road freight flows between Denmark's 11 Provinces by commodity
  - BIL54: Stock of passenger cars & electric vehicles (EVs) by municipality
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCES
from ..core.source import Source, SourceInfo
from ._statbank import fetch_statbank, parse_num, read_statbank_csv

# Exact WGS84 coordinates for Denmark's principal commercial seaports (matching SKIB421 codes/names).
PORT_COORDS: dict[str, tuple[str, float, float, str]] = {
    "00025": ("Københavns Havn (CMP)", 12.608, 55.714, "coastal"),
    "00395": ("Aarhus Havn", 10.228, 56.148, "coastal"),
    "00325": ("Fredericia Havn (ADP)", 9.754, 55.556, "coastal"),
    "00290": ("Esbjerg Havn", 8.438, 55.465, "coastal"),
    "00730": ("Port of Aalborg", 10.051, 57.056, "coastal"),
    "00735": ("Aalborg Portland Havn", 9.974, 57.068, "coastal"),
    "00115": ("Kalundborg Havn", 11.090, 55.676, "coastal"),
    "00116": ("Statoil-Havnen (Kalundborg Refinery)", 11.097, 55.656, "coastal"),
    "00050": ("Helsingør Havn", 12.616, 56.033, "coastal"),
    "00165": ("Rødby Færgehavn", 11.352, 54.654, "coastal"),
    "00145": ("Gedser Havn", 11.926, 54.573, "coastal"),
    "00695": ("Hirtshals Havn", 9.964, 57.595, "coastal"),
    "00690": ("Frederikshavn Havn", 10.548, 57.434, "coastal"),
    "00720": ("Skagen Havn", 10.594, 57.717, "coastal"),
    "00090": ("Rønne Havn (Bornholm)", 14.691, 55.098, "coastal"),
    "00240": ("Odense Havn (Lindø)", 10.531, 55.475, "coastal"),
    "00340": ("Kolding Havn", 9.490, 55.490, "coastal"),
    "00345": ("Vejle Havn", 9.555, 55.706, "coastal"),
    "00315": ("Aabenraa Havn", 9.431, 55.039, "coastal"),
    "00385": ("Enstedværkets Havn", 9.442, 55.019, "coastal"),
    "00430": ("Randers Havn", 10.049, 56.458, "coastal"),
    "00415": ("Grenaa Havn", 10.923, 56.410, "coastal"),
    "00365": ("Horsens Havn", 9.862, 55.856, "coastal"),
    "00075": ("Køge Havn", 12.195, 55.455, "coastal"),
    "00150": ("Nakskov Havn", 11.124, 54.832, "coastal"),
    "00155": ("Nykøbing F. Havn", 11.860, 54.769, "coastal"),
    "00225": ("Nyborg Havn", 10.793, 55.308, "coastal"),
    "00245": ("Svendborg Havn", 10.615, 55.058, "coastal"),
    "00625": ("Hanstholm Havn", 8.600, 57.123, "coastal"),
    "00650": ("Thyborøn Havn", 8.222, 56.701, "coastal"),
    "00580": ("Skive Havn", 9.048, 56.565, "coastal"),
    "00120": ("Korsør Havn", 11.137, 55.331, "coastal"),
    "00130": ("Næstved Havn", 11.747, 55.225, "coastal"),
    "00175": ("Vordingborg Havn", 11.894, 55.002, "coastal"),
    "00305": ("Sønderborg Havn", 9.786, 54.910, "coastal"),
    "00030": ("Asnæsværkets Havn", 11.076, 55.661, "coastal"),
    "00035": ("Avedøreværkets Havn", 12.482, 55.599, "coastal"),
    "00110": ("Stigsnæs Havn (Gulfhavn)", 11.257, 55.203, "coastal"),
}

# Exact coordinates & IATA codes for all manned public Danish airports (matching FLYV31/FLYV41 codes).
AIRPORT_META: dict[str, tuple[str, str, str, float, float]] = {
    "10015": ("CPH", "Københavns Lufthavn (Kastrup)", "København", 12.6560, 55.6180),
    "10020": ("BLL", "Billund Lufthavn", "Billund", 9.1518, 55.7403),
    "10030": ("AAL", "Aalborg Lufthavn", "Aalborg", 9.8492, 57.0928),
    "10025": ("AAR", "Aarhus Airport", "Aarhus", 10.6190, 56.3000),
    "10045": ("RNN", "Bornholms Lufthavn", "Rønne", 14.7596, 55.0633),
    "10035": ("EBJ", "Esbjerg Lufthavn", "Esbjerg", 8.5534, 55.5259),
    "10055": ("SGD", "Sønderborg Lufthavn", "Sønderborg", 9.7917, 54.9644),
    "10040": ("KRP", "Midtjyllands Lufthavn (Karup)", "Karup", 9.1246, 56.2975),
    "10050": ("RKE", "Roskilde Lufthavn", "Roskilde", 12.1314, 55.5856),
    "10065": ("ODE", "H.C. Andersen Airport", "Odense", 10.3309, 55.4767),
    "10060": ("TED", "Thisted Lufthavn", "Thisted", 8.7052, 57.0688),
}


class DkTransport(Source):
    info = SourceInfo(
        id="dst_transport",
        title="StatBank Denmark: Ports, Airports, Domestic Freight & Vehicles",
        publisher="Statistics Denmark (Danmarks Statistik)",
        homepage="https://www.statbank.dk/",
        license="Statistics Denmark Open Data (CC BY 4.0)",
        description="Commercial seaport throughput (SKIB421), inter-province maritime freight (SKIB481), "
        "airport passenger and air cargo volumes (FLYV31, FLYV41), inter-province road freight by goods category "
        "(NVG23), and municipal vehicle / electric car stock (BIL54).",
        used_for=["Ports & airports", "Trade routes (inter-province road & sea freight)", "Electric cars lens"],
    )

    def fetch(self, force: bool = False) -> None:
        prov_codes = [p["fips"] for p in PROVINCES]
        muni_codes = ["000"] + sorted(MUNICIPALITIES)

        fetch_statbank(
            self, "SKIB421",
            {"HAVN": ["*"], "ENHED": ["1000", "1010"], "Tid": ["2024", "2025"]},
            "skib421_ports.csv", force=force,
        )
        fetch_statbank(
            self, "SKIB481",
            {
                "PÅREGION": ["F000"] + [f"F{c}" for c in prov_codes],
                "AFREGION": ["T000"] + [f"T{c}" for c in prov_codes],
                "ENHED": ["0075", "0076"],
                "Tid": ["2024", "2025"],
            },
            "skib481_sea_flows.csv", force=force,
        )
        fetch_statbank(
            self, "FLYV31",
            {"LUFTHAVN": ["*"], "PASSAGER": ["7010"], "Tid": ["2024", "2025"]},
            "flyv31_airports_pax.csv", force=force,
        )
        fetch_statbank(
            self, "FLYV41",
            {"LUFTHAVN": ["*"], "TRANSPORT": ["0000"], "Tid": ["2024", "2025"]},
            "flyv41_airports_cargo.csv", force=force,
        )
        fetch_statbank(
            self, "NVG23",
            {
                "ENHED": ["*"],
                "PÅREGION": ["000"] + prov_codes,
                "AFREGION": ["000"] + prov_codes,
                "GODS": ["*"],
                "Tid": ["2024", "2025"],
            },
            "nvg23_road_flows.csv", force=force,
        )
        fetch_statbank(
            self, "BIL54",
            {
                "OMRÅDE": muni_codes,
                "BILTYPE": ["4000101002"],
                "BRUG": ["1000"],
                "DRIV": ["20200", "20225", "20232"],
                "Tid": ["2026M10"],
            },
            "bil54_evs.csv", force=force,
        )

    def process(self) -> dict:
        # 1. Ports (SKIB421) — unit 1000 is 1000 tonnes
        ports_raw: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "skib421_ports.csv"):
            h = r["HAVN"].strip()
            yr = r["Tid"].strip()
            if r["ENHED"].strip() != "1000":
                continue
            v = parse_num(r["INDHOLD"])
            if v is not None and v > 0:
                ports_raw[h][yr] = v * 1000.0  # tonnes

        ports = []
        for code, (name, lon, lat, ptype) in PORT_COORDS.items():
            yrs = ports_raw.get(code) or {}
            yr = "2025" if "2025" in yrs else ("2024" if "2024" in yrs else None)
            if not yr:
                continue
            ports.append(
                {
                    "id": code,
                    "name": name,
                    "type": ptype,
                    "tons": round(yrs[yr]),
                    "year": int(yr),
                    "lon": lon,
                    "lat": lat,
                }
            )
        ports.sort(key=lambda x: -x["tons"])

        # 2. Airports (FLYV31 pax in 1000s, FLYV41 cargo in tonnes)
        pax_by: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "flyv31_airports_pax.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                pax_by[r["LUFTHAVN"].strip()][r["Tid"].strip()] = v * 1000.0

        cargo_by: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "flyv41_airports_cargo.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                cargo_by[r["LUFTHAVN"].strip()][r["Tid"].strip()] = v  # tonnes

        airports = []
        for code, (iata, name, city, lon, lat) in AIRPORT_META.items():
            p25 = pax_by.get(code, {}).get("2025")
            p24 = pax_by.get(code, {}).get("2024")
            pax = p25 if p25 is not None else p24
            yr = 2025 if p25 is not None else 2024
            c_tonnes = cargo_by.get(code, {}).get(str(yr))
            if pax is None and (c_tonnes is None or c_tonnes <= 0):
                continue
            airports.append(
                {
                    "id": iata,
                    "code": code,
                    "name": name,
                    "city": city,
                    "enplanements": round(pax) if pax is not None else None,
                    "enplanements_prev": round(p24) if p24 is not None else None,
                    "cargo_tonnes": round(c_tonnes) if c_tonnes is not None and c_tonnes > 0 else None,
                    "year": yr,
                    "lon": lon,
                    "lat": lat,
                }
            )
        airports.sort(key=lambda x: -(x["enplanements"] or 0))

        # 3. Road freight flows (NVG23)
        road_flows: dict[tuple[str, str], dict] = defaultdict(lambda: {"tons_k": 0.0, "tkm_m": 0.0, "goods": defaultdict(float)})
        # Inspect available unit codes in NVG23 dynamically
        nvg_rows = read_statbank_csv(self.raw_dir / "nvg23_road_flows.csv")
        latest_nvg = max((r["Tid"].strip() for r in nvg_rows if parse_num(r["INDHOLD"])), default="2025")
        for r in nvg_rows:
            if r["Tid"].strip() != latest_nvg:
                continue
            a, b = r["PÅREGION"].strip(), r["AFREGION"].strip()
            if a == "000" or b == "000":
                continue
            v = parse_num(r["INDHOLD"])
            if v is None or v <= 0:
                continue
            unit = r["ENHED"].strip()
            gods = r["GODS"].strip()
            if unit == "0060":  # 1000 tonnes
                if gods == "100":
                    road_flows[(a, b)]["tons_k"] += v
                else:
                    road_flows[(a, b)]["goods"][gods] += v
            elif unit == "0080" and gods == "100":  # million tonne-km
                road_flows[(a, b)]["tkm_m"] += v

        # 4. Sea freight flows (SKIB481)
        sea_flows: dict[tuple[str, str], dict] = defaultdict(lambda: {"tons_k": 0.0, "tkm_m": 0.0})
        sea_rows = read_statbank_csv(self.raw_dir / "skib481_sea_flows.csv")
        latest_sea = max((r["Tid"].strip() for r in sea_rows if parse_num(r["INDHOLD"])), default="2025")
        for r in sea_rows:
            if r["Tid"].strip() != latest_sea:
                continue
            a, b = r["PÅREGION"].strip().lstrip("F"), r["AFREGION"].strip().lstrip("T")
            if a == "000" or b == "000":
                continue
            v = parse_num(r["INDHOLD"])
            if v is None or v <= 0:
                continue
            if r["ENHED"].strip() == "0075":
                sea_flows[(a, b)]["tons_k"] += v
            elif r["ENHED"].strip() == "0076":
                sea_flows[(a, b)]["tkm_m"] += v

        # 5. EV & car stock by municipality (BIL54)
        cars_by_muni: dict[str, dict[str, float]] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "bil54_evs.csv"):
            v = parse_num(r["INDHOLD"])
            if v is None:
                continue
            cars_by_muni[r["OMRÅDE"].strip()][r["DRIV"].strip()] = v
        ev_by_muni = {}
        for code, d in cars_by_muni.items():
            tot = d.get("20200", 0.0)
            ev = d.get("20225", 0.0)
            phev = d.get("20232", 0.0)
            ev_by_muni[code] = {
                "cars_total": round(tot),
                "ev_count": round(ev),
                "phev_count": round(phev),
                "ev_share": round(ev / tot, 4) if tot > 0 else None,
            }

        print(f"    {len(ports)} ports, {len(airports)} airports, {len(road_flows)} road pairs, {len(sea_flows)} sea pairs, {len(ev_by_muni)} EV records")
        return {
            "vintage": f"StatBank Denmark SKIB421/481 ({latest_sea}), FLYV31/41 (2025), NVG23 ({latest_nvg}), BIL54 (2026M10)",
            "_files": [
                "skib421_ports.csv", "skib481_sea_flows.csv",
                "flyv31_airports_pax.csv", "flyv41_airports_cargo.csv",
                "nvg23_road_flows.csv", "bil54_evs.csv",
            ],
            "ports": ports,
            "airports": airports,
            "road_year": int(latest_nvg),
            "sea_year": int(latest_sea),
            "road_flows": {
                f"{a}->{b}": {"tons_k": round(d["tons_k"], 2), "tkm_m": round(d["tkm_m"], 2), "goods": dict(d["goods"])}
                for (a, b), d in road_flows.items()
            },
            "sea_flows": {
                f"{a}->{b}": {"tons_k": round(d["tons_k"], 2), "tkm_m": round(d["tkm_m"], 2)}
                for (a, b), d in sea_flows.items()
            },
            "ev_by_muni": ev_by_muni,
        }
