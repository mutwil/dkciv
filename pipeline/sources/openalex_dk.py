"""OpenAlex global open bibliographic graph filtered to Denmark (country_code:DK):
  - Top 200 Danish research institutions (universities, university hospitals, R&D companies, institutes)
    with total works, citation counts, h-index, 2-year mean citedness and geocoded coordinates.
  - Annual Danish scientific publication output (2015–2025).
  - Top scientific research fields for Denmark (2020–2025).
"""

from __future__ import annotations

import json
import math
from collections import defaultdict

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS
from ..core.source import Source, SourceInfo

URL_INSTITUTIONS = (
    "https://api.openalex.org/institutions"
    "?filter=country_code:DK&sort=works_count:desc&per-page=200"
)
URL_BY_YEAR = (
    "https://api.openalex.org/works"
    "?filter=authorships.institutions.country_code:DK,publication_year:2015-2025"
    "&group_by=publication_year"
)
URL_FIELDS = (
    "https://api.openalex.org/works"
    "?filter=authorships.institutions.country_code:DK,publication_year:2020-2025"
    "&group_by=primary_topic.field.id"
)

# Explicit city/suburb & institution overrides so Greater Copenhagen campuses map to their real kommune
CITY_TO_MUNI = {
    "kongens lyngby": "173",
    "lyngby": "173",
    "frederiksberg": "147",
    "herlev": "163",
    "hvidovre": "167",
    "glostrup": "161",
    "bagsværd": "159",
    "bagsvaerd": "159",
    "søborg": "159",
    "soborg": "159",
    "gladsaxe": "159",
    "gentofte": "157",
    "hellerup": "157",
    "charlottenlund": "157",
    "ballerup": "151",
    "måløv": "151",
    "malov": "151",
    "hørsholm": "223",
    "horsholm": "223",
    "birkerød": "230",
    "birkeroed": "230",
    "nærum": "230",
    "hillerød": "219",
    "hillerod": "219",
    "roskilde": "265",
    "køge": "259",
    "koge": "259",
    "taastrup": "169",
    "høje-taastrup": "169",
    "brøndby": "153",
    "albertslund": "165",
    "rødovre": "175",
    "kastrup": "185",
    "tårnby": "185",
    "copenhagen": "101",
    "københavn": "101",
    "aarhus": "751",
    "århus": "751",
    "odense": "461",
    "aalborg": "851",
    "ålborg": "851",
    "esbjerg": "561",
    "kolding": "621",
    "sønderborg": "540",
    "vejle": "630",
    "horsens": "615",
    "randers": "730",
    "viborg": "791",
    "herning": "657",
    "silkeborg": "740",
    "slagelse": "330",
    "næstved": "370",
    "holbæk": "316",
    "kalundborg": "326",
    "rønne": "400",
    "bornholm": "400",
    "helsingør": "217",
    "svendborg": "479",
    "holstebro": "661",
    "aabenraa": "580",
    "haderslev": "510",
    "fredericia": "607",
    "hjørring": "860",
    "skive": "779",
    "thisted": "787",
    "ringsted": "329",
    "nyborg": "450",
    "middelfart": "410",
    "korsør": "330",
    "tjele": "791",
    "foulum": "791",
    "flakkebjerg": "330",
    "risø": "265",
}

NAME_MUNI_HINTS = [
    ("technical university of denmark", "173"),
    ("copenhagen business school", "147"),
    ("frederiksberg hospital", "147"),
    ("herlev hospital", "163"),
    ("hvidovre hospital", "167"),
    ("glostrup hospital", "161"),
    ("gentofte hospital", "157"),
    ("steno diabetes center copenhagen", "163"),
    ("novo nordisk", "159"),
    ("novozymes", "159"),
    ("novonesis", "173"),
    ("roskilde university", "265"),
    ("zealand university hospital", "265"),
    ("nordsjællands hospital", "219"),
    ("hillerød hospital", "219"),
    ("lundbeck", "101"),
    ("leo pharma", "151"),
    ("vestas", "751"),
    ("ørsted", "157"),
    ("danfoss", "540"),
    ("grundfos", "791"),
    ("topsoe", "173"),
    ("haldor topsøe", "173"),
    ("chr. hansen", "223"),
    ("bavarian nordic", "157"),
    ("alk-abelló", "223"),
    ("dhi", "223"),
]


def _nearest_muni(lon: float, lat: float) -> str:
    cos_lat = math.cos(math.radians(lat))
    best_code = "101"
    best_d2 = float("inf")
    for code, (_prov, _mname, _town, mlon, mlat) in MUNICIPALITIES.items():
        dx = (lon - mlon) * cos_lat
        dy = lat - mlat
        d2 = dx * dx + dy * dy
        if d2 < best_d2:
            best_d2 = d2
            best_code = code
    return best_code


def _resolve_muni(name: str, city: str, lon: float | None, lat: float | None) -> str | None:
    low_name = name.lower()
    for needle, code in NAME_MUNI_HINTS:
        if needle in low_name:
            return code
    low_city = city.strip().lower()
    if low_city in CITY_TO_MUNI:
        return CITY_TO_MUNI[low_city]
    # Also match official municipality / town names
    for code, (_prov, mname, town, _mlon, _mlat) in MUNICIPALITIES.items():
        if low_city and (low_city == mname.lower() or low_city == town.lower()):
            return code
    if lon is not None and lat is not None:
        return _nearest_muni(lon, lat)
    return None


class OpenAlexDK(Source):
    info = SourceInfo(
        id="openalex_dk",
        title="OpenAlex: Danish Scientific Output, Institutions & Research Fields",
        publisher="OpenAlex (OurResearch)",
        homepage="https://openalex.org/",
        license="CC0 1.0 Public Domain",
        description=(
            "Open bibliographic index of global scholarly works filtered to Danish institutions "
            "(country_code:DK): top 200 universities, university hospitals, R&D firms and research "
            "institutes with works, citations and h-indices; annual national publication output "
            "(2015–2025); and top scientific fields (2020–2025)."
        ),
        used_for=[
            "Knowledge advisor (Scientific Output: institutions, citations, annual trend & fields)",
            "Scientific output lens & municipal research counts in Explorer",
            "Fascinating Denmark research facts (citations, Novo Nordisk R&D, papers per capita)",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(URL_INSTITUTIONS, "dk_institutions.json", force=force)
        self.download(URL_BY_YEAR, "dk_works_by_year.json", force=force)
        self.download(URL_FIELDS, "dk_fields.json", force=force)

    def process(self) -> dict:
        inst_doc = json.loads((self.raw_dir / "dk_institutions.json").read_text(encoding="utf-8"))
        year_doc = json.loads((self.raw_dir / "dk_works_by_year.json").read_text(encoding="utf-8"))
        field_doc = json.loads((self.raw_dir / "dk_fields.json").read_text(encoding="utf-8"))

        total_inst = int(inst_doc.get("meta", {}).get("count") or 0)
        institutions = []
        by_muni: dict[str, dict] = defaultdict(lambda: {
            "works": 0, "citations": 0, "inst_count": 0, "top_inst": None, "top_works": 0,
        })

        for r in inst_doc.get("results", []):
            name = (r.get("display_name") or "").strip()
            if not name:
                continue
            geo = r.get("geo") or {}
            lat = geo.get("latitude")
            lon = geo.get("longitude")
            city = (geo.get("city") or "").strip()
            # Keep only institutions within mainland Denmark + Bornholm bounds (skip stray Greenland/Faroes)
            if lat is not None and lon is not None:
                if not (54.4 <= lat <= 57.9 and 7.8 <= lon <= 15.4):
                    continue
            muni = _resolve_muni(name, city, lon, lat)
            if not muni or muni not in MUNICIPALITIES:
                continue
            pfips, mname, town, mlon, mlat = MUNICIPALITIES[muni]
            # Use municipality centroid if OpenAlex omitted exact geo
            if lat is None or lon is None:
                lat, lon = mlat, mlon
            abbr = PROVINCE_BY_FIPS[pfips]["abbr"]
            works = int(r.get("works_count") or 0)
            cites = int(r.get("cited_by_count") or 0)
            stats = r.get("summary_stats") or {}
            h_idx = int(stats.get("h_index") or 0)
            c2yr = round(float(stats.get("2yr_mean_citedness") or 0.0), 2)
            itype = (r.get("type") or "other").strip().lower()
            short_id = (r.get("id") or "").rsplit("/", 1)[-1]

            institutions.append({
                "id": short_id,
                "name": name,
                "type": itype,
                "city": city or town,
                "muni": muni,
                "state": abbr,
                "lat": round(float(lat), 5),
                "lon": round(float(lon), 5),
                "works": works,
                "citations": cites,
                "h_index": h_idx,
                "citedness_2yr": c2yr,
                "homepage": r.get("homepage_url") or None,
            })

            bm = by_muni[muni]
            bm["works"] += works
            bm["citations"] += cites
            bm["inst_count"] += 1
            if works > bm["top_works"]:
                bm["top_works"] = works
                bm["top_inst"] = name

        institutions.sort(key=lambda x: -x["works"])

        by_year = sorted(
            [
                {"year": int(g["key"]), "works": int(g["count"])}
                for g in year_doc.get("group_by", [])
                if str(g.get("key", "")).isdigit()
            ],
            key=lambda x: x["year"],
        )

        top_fields = sorted(
            [
                {
                    "id": str(g.get("key", "")).rsplit("/", 1)[-1],
                    "name": (g.get("key_display_name") or "").strip(),
                    "works": int(g.get("count") or 0),
                }
                for g in field_doc.get("group_by", [])
                if g.get("key_display_name")
            ],
            key=lambda x: -x["works"],
        )[:15]

        yr_map = {y["year"]: y["works"] for y in by_year}
        recent_yrs = [yr_map[y] for y in range(2020, 2026) if y in yr_map]
        works_annual_avg = int(round(sum(recent_yrs) / len(recent_yrs))) if recent_yrs else 0
        works_2024 = yr_map.get(2024) or (by_year[-1]["works"] if by_year else 0)
        works_2025 = yr_map.get(2025) or works_2024
        top_cites = sum(x["citations"] for x in institutions)
        top_works = sum(x["works"] for x in institutions)

        print(
            f"    OpenAlex DK: {total_inst:,} institutions ({len(institutions)} mapped across {len(by_muni)} kommuner) · "
            f"2024={works_2024:,} / 2025={works_2025:,} works · top field={top_fields[0]['name'] if top_fields else '?'}"
        )
        return {
            "vintage": "OpenAlex (2015–2025, snapshot 2026)",
            "_files": ["dk_institutions.json", "dk_works_by_year.json", "dk_fields.json"],
            "national": {
                "total_institutions": total_inst,
                "mapped_institutions": len(institutions),
                "works_2024": works_2024,
                "works_2025": works_2025,
                "works_annual_avg": works_annual_avg,
                "top200_works": top_works,
                "top200_citations": top_cites,
            },
            "institutions": institutions,
            "by_muni": dict(by_muni),
            "by_year": by_year,
            "top_fields": top_fields,
        }
