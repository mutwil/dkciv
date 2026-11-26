"""Danish energy infrastructure: live municipal wind/solar/thermal capacity from Energi Data Service
(Energinet), paired with major Danish offshore wind parks, CHP power stations, oil/gas hubs and quarries.
"""

from __future__ import annotations

import json
from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS
from ..core.source import Source, SourceInfo

EDS_URL = (
    "https://api.energidataservice.dk/dataset/CapacityPerMunicipality"
    "?limit=400&sort=Month%20DESC"
)
EDS_FILE = "eds_capacity_per_municipality.json"

# Major real Danish power stations, offshore wind farms, energy/refinery hubs and mineral quarries
# (Energistyrelsen Stamdataregister / Energinet / GEUS published capacities & coordinates).
MAJOR_SITES = [
    # Offshore Wind Parks (Energistyrelsen / Energinet)
    {"type": "offshore_wind", "name": "Kriegers Flak", "lon": 12.90, "lat": 55.02, "value": 605, "muni": "336", "detail": "72 turbines · Baltic Sea (Vattenfall)"},
    {"type": "offshore_wind", "name": "Horns Rev 3", "lon": 7.70, "lat": 55.70, "value": 407, "muni": "573", "detail": "49 turbines · North Sea (Vattenfall)"},
    {"type": "offshore_wind", "name": "Anholt Havmøllepark", "lon": 11.21, "lat": 56.60, "value": 400, "muni": "707", "detail": "111 turbines · Kattegat (Ørsted)"},
    {"type": "offshore_wind", "name": "Horns Rev 2", "lon": 7.58, "lat": 55.60, "value": 209, "muni": "561", "detail": "91 turbines · North Sea (Ørsted)"},
    {"type": "offshore_wind", "name": "Rødsand 2", "lon": 11.54, "lat": 54.56, "value": 207, "muni": "360", "detail": "90 turbines · Fehmarn Belt (RWE)"},
    {"type": "offshore_wind", "name": "Vesterhav Nord", "lon": 8.05, "lat": 56.62, "value": 176, "muni": "665", "detail": "21 turbines · North Sea (Vattenfall)"},
    {"type": "offshore_wind", "name": "Vesterhav Syd", "lon": 8.05, "lat": 56.07, "value": 168, "muni": "760", "detail": "20 turbines · North Sea (Vattenfall)"},
    {"type": "offshore_wind", "name": "Nysted (Rødsand 1)", "lon": 11.71, "lat": 54.55, "value": 166, "muni": "376", "detail": "72 turbines · Baltic Sea (Ørsted)"},
    {"type": "offshore_wind", "name": "Horns Rev 1", "lon": 7.91, "lat": 55.49, "value": 160, "muni": "561", "detail": "80 turbines · North Sea (Vattenfall/Ørsted)"},
    {"type": "offshore_wind", "name": "Middelgrunden", "lon": 12.67, "lat": 55.69, "value": 40, "muni": "101", "detail": "20 turbines · Øresund (cooperative / HOFOR)"},
    {"type": "offshore_wind", "name": "Samsø Havmøllepark", "lon": 10.58, "lat": 55.72, "value": 23, "muni": "741", "detail": "10 turbines · Paludans Flak (100% renewable island)"},
    # Central CHP / Biomass / Thermal Power Stations (Energinet)
    {"type": "biomass_chp", "name": "Avedøreværket", "lon": 12.481, "lat": 55.603, "value": 793, "muni": "167", "detail": "Biomass & multifuel CHP · Ørsted (Hvidovre)"},
    {"type": "biomass_chp", "name": "Studstrupværket", "lon": 10.346, "lat": 56.250, "value": 700, "muni": "751", "detail": "Wood-pellet CHP · Ørsted (Aarhus)"},
    {"type": "biomass_chp", "name": "Amagerværket", "lon": 12.628, "lat": 55.687, "value": 565, "muni": "101", "detail": "BIO4 wood-chip CHP · HOFOR (København)"},
    {"type": "biomass_chp", "name": "Skærbækværket", "lon": 9.615, "lat": 55.512, "value": 392, "muni": "607", "detail": "Wood-chip CHP · Ørsted (Fredericia)"},
    {"type": "biomass_chp", "name": "Fynsværket", "lon": 10.409, "lat": 55.426, "value": 410, "muni": "461", "detail": "Biomass & waste CHP · Fjernvarme Fyn (Odense)"},
    {"type": "biomass_chp", "name": "Asnæsværket", "lon": 11.080, "lat": 55.661, "value": 402, "muni": "326", "detail": "Wood-chip CHP & industrial steam · Ørsted (Kalundborg)"},
    {"type": "coal_plant", "name": "Nordjyllandsværket", "lon": 10.038, "lat": 57.075, "value": 411, "muni": "851", "detail": "CHP station · Aalborg Forsyning"},
    {"type": "biomass_chp", "name": "Esbjergværket", "lon": 8.456, "lat": 55.458, "value": 378, "muni": "561", "detail": "CHP & district heating hub (Esbjerg)"},
    {"type": "gas_plant", "name": "Kyndbyværket", "lon": 11.883, "lat": 55.812, "value": 640, "muni": "250", "detail": "Peak-load reserve station · Ørsted (Hornsherred)"},
    {"type": "biomass_chp", "name": "Herningværket", "lon": 8.952, "lat": 56.127, "value": 89, "muni": "657", "detail": "Wood-chip & gas CHP · Ørsted (Herning)"},
    {"type": "biomass_chp", "name": "Viborg Kraftvarmeværk", "lon": 9.423, "lat": 56.447, "value": 57, "muni": "791", "detail": "Combined heat & power (Viborg)"},
    {"type": "biomass_chp", "name": "Amager Bakke (CopenHill)", "lon": 12.620, "lat": 55.685, "value": 63, "muni": "101", "detail": "Waste-to-energy CHP & rooftop ski slope (ARC)"},
    # Geothermal
    {"type": "geothermal", "name": "Aarhus Geotermi (Innargi)", "lon": 10.17, "lat": 56.18, "value": 110, "muni": "751", "detail": "EU's largest geothermal district heating plant (110 MWth)"},
    {"type": "geothermal", "name": "Thisted Geotermiske Anlæg", "lon": 8.70, "lat": 56.96, "value": 7, "muni": "787", "detail": "Denmark's first geothermal plant (since 1984)"},
    {"type": "geothermal", "name": "Sønderborg Geotermi", "lon": 9.81, "lat": 54.92, "value": 12, "muni": "540", "detail": "Deep geothermal district heating"},
    # North Sea Oil & Gas Terminals / Refineries (Energistyrelsen)
    {"type": "oil", "name": "Fredericia Raffinaderi & Råolieterminal", "lon": 9.750, "lat": 55.588, "value": 3400, "muni": "607", "detail": "Cross-Jutland North Sea crude pipeline terminus (Crossbridge Energy)"},
    {"type": "oil", "name": "Kalundborg Refinery", "lon": 11.102, "lat": 55.662, "value": 5500, "muni": "326", "detail": "Denmark's largest refinery (5.5 Mt/yr capacity)"},
    {"type": "gas", "name": "Nybro Gasbehandlingsanlæg", "lon": 8.316, "lat": 55.691, "value": 1800, "muni": "573", "detail": "North Sea Tyra/Baltic Pipe gas landing terminal (Energinet)"},
    {"type": "gas", "name": "Lille Torup Gaslager", "lon": 9.390, "lat": 56.605, "value": 500, "muni": "791", "detail": "Salt-cavern underground gas storage (Gas Storage Denmark)"},
    {"type": "gas", "name": "Stenlille Gaslager", "lon": 11.585, "lat": 55.537, "value": 450, "muni": "340", "detail": "Aquifer underground gas storage (Zealand)"},
    # Mineral Quarries & Industrial Raw Materials (GEUS)
    {"type": "mineral_chalk", "name": "Aalborg Portland (Rørdal Kridtgrav)", "lon": 9.972, "lat": 57.060, "value": 2400000, "muni": "851", "detail": "White chalk quarry & Denmark's sole cement works (~2.4 Mt/yr)"},
    {"type": "mineral_chalk", "name": "Faxe Kalkbrud", "lon": 12.132, "lat": 55.256, "value": 850000, "muni": "320", "detail": "63-million-year-old coral limestone quarry (Lhoist)"},
    {"type": "mineral_salt", "name": "Dansk Salt (Mariager)", "lon": 9.985, "lat": 56.652, "value": 600000, "muni": "846", "detail": "Hvornum salt diapir brining & vacuum salt plant (~600 kt/yr)"},
    {"type": "mineral_clay", "name": "Fur & Mors Molerbrud", "lon": 8.990, "lat": 56.835, "value": 250000, "muni": "773", "detail": "Unique Eocene diatomite (moler) quarries (Damolin / Skamol)"},
    {"type": "mineral_granite", "name": "Moseløkken & Rønne Granit", "lon": 14.765, "lat": 55.265, "value": 320000, "muni": "400", "detail": "Precambrian Baltic granite quarries on Bornholm"},
]


class EnergiData(Source):
    info = SourceInfo(
        id="energidata",
        title="Energi Data Service (Capacity per Municipality) & Major Power Sites",
        publisher="Energinet (Danish TSO) & Danish Energy Agency (Energistyrelsen)",
        homepage="https://www.energidataservice.dk/",
        license="Open Data DK / Energinet Open Data",
        description="Monthly installed electricity generation capacity by Danish municipality (onshore wind, "
        "offshore wind, solar PV, central thermal/biomass CHP), combined with Energistyrelsen / GEUS major "
        "offshore wind parks, CHP power stations, North Sea energy terminals and mineral quarries.",
        used_for=["Power plants, offshore & onshore wind farms, solar parks", "Energy & Resources advisor", "Province energy mix"],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(EDS_URL, EDS_FILE, force=force)

    def process(self) -> dict:
        raw = json.loads((self.raw_dir / EDS_FILE).read_text(encoding="utf-8"))
        records = raw.get("records", [])
        latest_month = records[0]["Month"][:10] if records else "unknown"
        by_muni: dict[str, dict] = {}
        for r in records:
            if r.get("Month", "")[:10] != latest_month:
                continue
            mcode = str(r.get("MunicipalityNo", "")).strip()
            if not mcode.isdigit():
                continue
            code = str(int(mcode)).zfill(3)
            if code not in MUNICIPALITIES:
                continue
            by_muni[code] = {
                "onshore_wind_mw": round(float(r.get("OnshoreWindCapacity") or 0.0), 2),
                "offshore_wind_mw": round(float(r.get("OffshoreWindCapacity") or 0.0), 2),
                "solar_mw": round(float(r.get("SolarPowerCapacity") or 0.0), 2),
                "ge100_mw": round(float(r.get("CapacityGe100MW") or 0.0), 2),
                "lt100_mw": round(float(r.get("CapacityLt100MW") or 0.0), 2),
                "n_onshore_turbines": int(r.get("NumberOnshoreWindGenerators") or 0),
                "n_offshore_turbines": int(r.get("NumberOffshoreWindGenerators") or 0),
                "n_solar_units": int(r.get("NumberSolarPanels") or 0),
            }
        tot_on = sum(v["onshore_wind_mw"] for v in by_muni.values())
        tot_off = sum(v["offshore_wind_mw"] for v in by_muni.values())
        tot_sol = sum(v["solar_mw"] for v in by_muni.values())
        print(
            f"    EDS {latest_month}: {len(by_muni)} kommuner · "
            f"onshore wind {tot_on:,.0f} MW · offshore wind {tot_off:,.0f} MW · solar {tot_sol:,.0f} MW"
        )
        return {
            "vintage": f"Energi Data Service ({latest_month}) & Energistyrelsen",
            "_files": [EDS_FILE],
            "month": latest_month,
            "by_municipality": by_muni,
            "major_sites": MAJOR_SITES,
        }
