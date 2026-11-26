"""Official Danish municipality polygons (all 98 kommuner from DAGI / Dataforsyningen via GeoJSON mirror)."""

from __future__ import annotations

import json

from ..core.dk_meta import MUNICIPALITIES, PROVINCE_BY_FIPS, geoid_of
from ..core.geo import geojson_rings
from ..core.source import Source, SourceInfo

URL = "https://raw.githubusercontent.com/magnuslarsen/geoJSON-Danish-municipalities/master/municipalities/municipalities.geojson"
FILE = "dk_municipalities.geojson"

# Name normalization fallback in case GeoJSON uses slightly different spelling/spacing.
_NAME_ALIASES = {
    "københavn": "101",
    "copenhagen": "101",
    "århus": "751",
    "aarhus": "751",
    "vesthimmerland": "820",
    "vesthimmerlands": "820",
    "nordfyn": "480",
    "nordfyns": "480",
    "bornholm": "400",
    "christiansø": "400",
    "høje taastrup": "169",
    "høje-taastrup": "169",
    "lyngby taarbæk": "173",
    "lyngby-taarbæk": "173",
    "faaborg midtfyn": "430",
    "faaborg-midtfyn": "430",
    "ikast brande": "756",
    "ikast-brande": "756",
    "ringkøbing skjern": "760",
    "ringkøbing-skjern": "760",
    "brønderslev-dronninglund": "810",
}


class DkBoundaries(Source):
    info = SourceInfo(
        id="dk_boundaries",
        title="Danish Administrative Boundaries (DAGI Kommuner GeoJSON)",
        publisher="Agency for Data Supply and Infrastructure (SDFI / Dataforsyningen) via open GeoJSON mirror",
        homepage="https://dataforsyningen.dk/",
        license="Danish Open Public Data (CC BY 4.0 / SDFE terms)",
        description="Official polygon outlines for all 98 Danish municipalities (kommuner), grouped into Denmark's "
        "11 statistical provinces (Landsdele / NUTS-3) including Bornholm.",
        used_for=["Land vs. water classification", "Province (Landsdel) borders", "Municipality hex lookup"],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(URL, FILE, force=force)

    def process(self) -> dict:
        raw = json.loads((self.raw_dir / FILE).read_text(encoding="utf-8"))
        by_name = {mname.lower(): code for code, (_, mname, *_) in MUNICIPALITIES.items()}
        by_name.update(_NAME_ALIASES)

        muni_rings: dict[str, list] = {code: [] for code in MUNICIPALITIES}
        unmatched = []

        for feat in raw.get("features", []):
            props = feat.get("properties") or {}
            code = None
            for k in ("KOMKODE", "komkode", "kode", "LAU_1", "id", "code"):
                v = props.get(k)
                if v is not None and str(v).strip().isdigit():
                    c = str(int(str(v).strip())).zfill(3)
                    if c == "411":
                        c = "400"  # Christiansø grouped with Bornholm
                    if c in MUNICIPALITIES:
                        code = c
                        break
            if code is None:
                for k in ("label_dk", "KOMNAVN", "navn", "name", "NAME", "label_en"):
                    v = props.get(k)
                    if isinstance(v, str) and v.strip():
                        key = v.strip().lower().replace(" kommune", "")
                        if key in by_name:
                            code = by_name[key]
                            break
            if code is None:
                unmatched.append(props)
                continue
            rings = geojson_rings(feat.get("geometry"))
            muni_rings[code].extend(rings)

        if unmatched:
            print(f"    ! dk_boundaries: {len(unmatched)} unmatched features: {unmatched[:3]}")

        municipalities = []
        province_rings: dict[str, list] = {p["fips"]: [] for p in PROVINCE_BY_FIPS.values()}
        for code in sorted(MUNICIPALITIES):
            prov, mname, town, lon, lat = MUNICIPALITIES[code]
            rings = muni_rings[code]
            province_rings[prov].extend(rings)
            municipalities.append(
                {
                    "code": code,
                    "geoid": geoid_of(code),
                    "province": prov,
                    "abbr": PROVINCE_BY_FIPS[prov]["abbr"],
                    "name": mname,
                    "town": town,
                    "lon": lon,
                    "lat": lat,
                    "rings": rings,
                }
            )

        provinces = [
            {
                "fips": p["fips"],
                "abbr": p["abbr"],
                "name": p["name"],
                "rings": province_rings[p["fips"]],
            }
            for p in PROVINCE_BY_FIPS.values()
        ]
        missing = [m["name"] for m in municipalities if not m["rings"]]
        print(f"    {len(municipalities)} municipalities ({len(missing)} empty), {len(provinces)} provinces")
        return {
            "vintage": "DAGI Municipal Boundaries (98 Kommuner)",
            "_files": [FILE],
            "provinces": provinces,
            "municipalities": municipalities,
        }
