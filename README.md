# dkciv — Danmark as a strategy game

An interactive Civilization-style 4X hex-grid atlas of **Denmark**, populated entirely from real public Danish and international datasets — inspired by and adapted from Andrej Karpathy's MIT-licensed [`usaciv`](https://karpathy.ai/usaciv/).

Every number on the map — elevation, bathymetry, land cover, GDP, jobs, scientific publications, PhD density, crime & bicycle thefts, municipal tax rates, summer houses, public libraries, election turnout, pigs vs people, wind & solar power capacity, seaports, airports, freight corridors, military installations, national parks, universities, Folkekirken membership, life expectancy, EV adoption, and storm-surge history — is reconciled onto a single **5 km corner-to-corner Albers equal-area hex grid** (`123 × 116` = 14,268 hexes, `2,675` Danish land hexes including **Bornholm** in its true Baltic Sea position, ~16.2 km²/hex).

---

## Quick Start

No build step, npm, or bundler required. The frontend is plain ES modules + Canvas 2D served directly from `web/`.

```bash
# Serve the pre-built map locally
python3 -m pipeline serve --port 8765
# Open http://127.0.0.1:8765/
```

To re-fetch all raw public data from scratch, rebuild all 17 JSON datasets in `web/data/`, and run all data-contract checks:

```bash
python3 -m pipeline fetch      # Downloads raw public datasets with SHA-256 manifests
python3 -m pipeline process    # Parses & reconciles raw data into processed tables
python3 -m pipeline build      # Builds web/data/*.json
python3 -m pipeline check      # Runs 18 integrity & conservation checks (population, GDP, contracts)
```

---

## Geography & Civ Mapping

- **Provinces (*Landsdele* / NUTS-3, 11)**: `Byen København`, `Københavns omegn`, `Nordsjælland`, `Bornholm`, `Østsjælland`, `Vest- og Sydsjælland`, `Fyn`, `Sydjylland`, `Østjylland`, `Vestjylland`, and `Nordjylland` — matching Statistics Denmark regional GDP accounts (`NRHP` / `NRBP10`).
- **Municipalities (*Kommuner*, 98)**: Full municipal coverage powering all 31 hex lenses and the 41-column Explorer scatter plot & table.
- **Cities (82)**: **København ★** (combining the 17 capital-region municipalities, ~1.43M residents) plus 81 municipal cities across Jutland, Funen, Zealand, Lolland-Falster, and Bornholm.
- **Yields**:
  - **Gold (GDP)** — Regional GDP in DKK (`StatBank NRHP` / `NRBP10`, ~3.09T kr).
  - **Food / Production / Science / Culture** — Real resident & workplace workforce counts (`StatBank PEND102`).
- **City View (82 cities)**:
  - **Citizens**: Real workforce roles, single-year age cohorts (`FOLK1A`), commute distances (`AFSTB3`), educational attainment (`HFUDD11`), Danish/immigrant origin (`FOLK1C`), plus a **Local Facts & Safety** mini-grid (crime, bike thefts, life expectancy, *kommuneskat*, PhDs/1K, summer houses, voter turnout, green kW/resident, and OpenAlex local research output).
  - **Districts**: Real employer-side specialization (`PEND102` day population + `GF12` DB07 enterprise clusters) translated into Campus, Commercial Hub, Industrial Zone, Harbor, Theater Square, Government Plaza, and Encampment districts.
- **31 Map Lenses (8 groups)**:
  - *People*: Population density, Median age, Immigrants, First-time mothers age.
  - *Prosperity*: Disposable income, Home value, Inequality (Gini), Municipal tax (*Kommuneskat*).
  - *Knowledge*: Higher education, **PhD holders / 1K**, **Scientific output (OpenAlex)**, Electric cars (EVs).
  - *Crime & safety*: **Crime rate (Penal Code)**, **Violent crime**, **Bicycle theft**, **Residential burglaries**.
  - *Daily life*: **Life expectancy**, **Summer houses (*Sommerhuse*)**, **Library visits**, **2025 Voter turnout**, Commute distance, Homeowners, Unemployment, Wellbeing & life.
  - *Faith*: Folkekirken %, Church membership tiers.
  - *Hazards*: Stormflod & storms.
  - *Land*: **Green power / person (kW)**, Forest, Farmland, Built-up land.
- **10 Advisors + Explorer (11 dashboards)**: Energy & Resources, Economy, People, Prosperity & Housing, **Knowledge** (OpenAlex scientific output across 772 Danish institutions, citations, h-index, annual 2015–2025 trend, top fields, PhD density, degrees & EVs), **Crime & Facts** (STRAF11 2025 breakdown & 10-year trend, 12 clickable *Fascinating Denmark* record-holder cards, Pigs & Livestock vs Humans, and 7 curious municipal leaderboards), Land, Military (*Forsvaret*), Commerce, Culture (33 Wonders, Folkekirken, wellbeing & storm surges), and Explorer.

---

## Real Public Data Sources (12 sources, 54 files)

1. **Statistics Denmark — Demographics (`dst_demographics`)**: `FOLK1A`, `FOLK1C`, `ARE207`, `AREALDK2`, `HFUDD11` (incl. `H80` PhDs), `KM6`, `HISBK`, `STRAF11` via StatBank API v1.
2. **Statistics Denmark — Economy & Labour (`dst_economy`)**: `NRHP`, `NRBP10`, `INDKP101`, `IFOR41`, `EJDFOE1`, `BOL101`, `AULP01`, `PEND102`, `AFSTB3`, `AFSTB4`, `GF12`.
3. **Statistics Denmark — Transport & Fleet (`dst_transport`)**: `SKIB421` (22 seaports), `SKIB481` (maritime flows), `FLYV31` / `FLYV41` (11 airports), `NVG23` (inter-province road haulage), `BIL54` (municipal EV share).
4. **Statistics Denmark — Crime & Society (`dst_society`)**: `STRAF11` (detailed 2025 municipal crime + 2015–2025 trend), `PSKAT` (2026 municipal & church tax), `BOL101` (2026 *sommerhuse*), `BIB2B` (2025 public libraries), `KVRES` (Nov 2025 municipal election turnout), `FOD111` (first-time mothers & fathers age), `HDYR07` (2025 pigs, cattle, sheep & horses by region).
5. **OpenAlex (`openalex_dk`)**: Open bibliographic index (CC0) covering 772 Danish research institutions (top 200 mapped with works, citations & h-index), annual Danish output (2015–2025), and top research fields (2020–2025).
6. **Energinet Energi Data Service (`energidata`)**: Live `CapacityPerMunicipality` (onshore wind, offshore wind, solar PV across 98 kommuner) + Energistyrelsen/GEUS major offshore wind parks, biomass CHP plants, geothermal stations, refineries/gas terminals, and quarries.
7. **ESA WorldCover 2021 v200 (`worldcover`)**: 10m Sentinel-2 land cover GeoTIFFs (`N54E006`, `N54E009`, `N54E012`, `N54E015`, `N57E009`).
8. **NOAA ETOPO1 (`etopo`)**: 1-arcminute topography & bathymetry across Denmark, Kattegat, Skagerrak, North Sea, and Baltic Sea.
9. **DAGI Municipal Boundaries (`dk_boundaries`)**: Official 98 Danish municipalities GeoJSON.
10. **Natural Earth 1:10m (`natural_earth`, `natural_earth_roads`)**: Coastlines, neighbouring countries (Sweden, Germany, Norway), rivers, lakes, motorways, and rail lines.
11. **Danish Parks, Universities, Landmarks, Defence & Storms (`dk_sites`)**: `MUS3`, `TURIST`, all 5 Danish National Parks + 5 nature monuments, all 8 Danish research universities, 15 UNESCO & national landmarks, 20 *Forsvaret* installations + 4 training ranges, and 13 *Naturskaderådet / Stormrådet* declared storm surges & windstorms (1999–2025).

Every raw file's URL, fetch timestamp, and SHA-256 checksum is recorded in `web/data/sources.json` and browseable inside the in-app **Almanac**.

---

## Attribution & License

Built on the open-source MIT-licensed web engine and visual architecture of [`usaciv`](https://karpathy.ai/usaciv/) (see `LICENSE-USACIV`). All Denmark data ingestion, projection, hex-grid reconciliation, and frontend localization were built specifically for `dkciv`.
