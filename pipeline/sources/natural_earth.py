"""Natural Earth 1:10m neighbouring countries, lakes, rivers, roads and railroads around Denmark."""

from __future__ import annotations

from ..core.geo import bbox_intersects, geojson_lines, geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

TAG = "v5.1.2"
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
BBOX = (6.5, 53.8, 16.5, 58.6)  # lon/lat window around Denmark + Bornholm + Sweden/Germany/Norway margin


class NaturalEarth(Source):
    info = SourceInfo(
        id="natural_earth",
        title="Natural Earth 1:10m (countries, lakes, rivers)",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Public domain",
        description="Neighbouring countries (Sweden, Germany, Norway — drawn under soft cartographic fog), "
        f"European lakes and major waterways, pinned to natural-earth-vector {TAG}.",
        used_for=["Foreign land (Sweden, Germany, Norway)", "Lakes", "Rivers"],
    )

    FILES = [
        "ne_10m_admin_0_countries",
        "ne_10m_lakes",
        "ne_10m_lakes_europe",
        "ne_10m_rivers_lake_centerlines",
        "ne_10m_rivers_europe",
    ]

    def _path(self, name: str) -> str:
        return f"{TAG}/{name}.geojson"

    def fetch(self, force: bool = False) -> None:
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def _features(self, name: str) -> list[dict]:
        return load_geojson(self.raw_dir / self._path(name))

    def process(self) -> dict:
        countries = []
        for f in self._features("ne_10m_admin_0_countries"):
            if f["properties"].get("ADM0_A3") == "DNK":
                continue
            rings = [r for r in geojson_rings(f["geometry"]) if bbox_intersects(r, BBOX)]
            if rings:
                countries.append({"name": f["properties"].get("ADMIN", "Foreign"), "rings": rings})

        lakes = []
        seen_lakes = set()
        for fname in ("ne_10m_lakes", "ne_10m_lakes_europe"):
            for f in self._features(fname):
                rings = [r for r in geojson_rings(f["geometry"]) if bbox_intersects(r, BBOX)]
                if rings:
                    nm = f["properties"].get("name") or ""
                    key = (nm, round(rings[0][0][0], 3), round(rings[0][0][1], 3))
                    if key not in seen_lakes:
                        seen_lakes.add(key)
                        lakes.append({"name": nm or None, "rings": rings})

        rivers = []
        seen_rv = set()
        for fname in ("ne_10m_rivers_lake_centerlines", "ne_10m_rivers_europe"):
            for f in self._features(fname):
                p = f["properties"]
                for line in geojson_lines(f["geometry"]):
                    if bbox_intersects(line, BBOX):
                        nm = p.get("name") or ""
                        key = (nm, round(line[0][0], 3), round(line[0][1], 3))
                        if key not in seen_rv:
                            seen_rv.add(key)
                            rivers.append(
                                {
                                    "name": nm or None,
                                    "rank": int(p.get("scalerank") or 8),
                                    "featurecla": p.get("featurecla") or "River",
                                    "line": line,
                                }
                            )
        print(f"    {len(countries)} neighbour countries, {len(lakes)} lakes, {len(rivers)} river segments")
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in self.FILES],
            "countries": countries,
            "lakes": lakes,
            "rivers": rivers,
        }


class NaturalEarthRoads(Source):
    info = SourceInfo(
        id="natural_earth_roads",
        title="Natural Earth 1:10m roads and railroads",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Public domain",
        description="Danish motorways (E20, E45, E47, E55, E39), primary highways, bridges, and main railway corridors "
        f"(Banedanmark network) as 1:10m vector line work, pinned to natural-earth-vector {TAG}.",
        used_for=["Motorways and major highways on the map", "Railways on the map"],
    )

    FILES = ["ne_10m_roads", "ne_10m_railroads"]

    def _path(self, name: str) -> str:
        return f"{TAG}/{name}.geojson"

    def fetch(self, force: bool = False) -> None:
        for name in self.FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def process(self) -> dict:
        roads, rail = [], []
        for f in load_geojson(self.raw_dir / self._path("ne_10m_roads")):
            p = f["properties"]
            if p.get("featurecla") == "Ferry" or p.get("type") == "Ferry Route":
                continue
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if not lines:
                continue
            roads.append(
                {
                    "sov": p.get("sov_a3"),
                    "level": p.get("level") or None,
                    "type": p.get("type") or None,
                    "name": (str(p.get("name")).strip() or None) if p.get("name") not in (None, "") else None,
                    "expressway": 1 if p.get("expressway") == 1 else 0,
                    "scalerank": p.get("scalerank"),
                    "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines],
                }
            )
        for f in load_geojson(self.raw_dir / self._path("ne_10m_railroads")):
            p = f["properties"]
            lines = [ln for ln in geojson_lines(f["geometry"]) if bbox_intersects(ln, BBOX)]
            if lines:
                rail.append(
                    {
                        "scalerank": p.get("scalerank"),
                        "category": p.get("category"),
                        "lines": [[(round(x, 4), round(y, 4)) for x, y in ln] for ln in lines],
                    }
                )
        print(f"    {len(roads)} road features, {len(rail)} rail features in Denmark window")
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in self.FILES],
            "roads": roads,
            "rail": rail,
        }
