"""ESA WorldCover 2021 v200 (10m Sentinel-2 satellite land cover) over Denmark & Bornholm.

Reads built-in GeoTIFF pyramid overviews (~160m resolution) using tifffile + numpy so we sample
hundreds of real satellite pixels per 5 km hex in a few seconds with zero external GIS tools.
"""

from __future__ import annotations

import numpy as np
import tifffile

from ..core.source import Source, SourceInfo

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
# 3°×3° tiles covering all of Denmark (8°E–15.2°E, 54.5°N–57.8°N) plus immediate neighbours
TILES = [
    ("N54E006", 6, 54),
    ("N54E009", 9, 54),
    ("N54E012", 12, 54),
    ("N54E015", 15, 54),
    ("N57E009", 9, 57),
]


class WorldCover(Source):
    info = SourceInfo(
        id="worldcover",
        title="ESA WorldCover 2021 v200 (10m Sentinel-2 land cover)",
        publisher="European Space Agency (ESA) / VITO",
        homepage="https://esa-worldcover.org/",
        license="CC BY 4.0",
        description="Global 10 m satellite land cover classification (tree cover, shrub/heath, grassland, cropland, "
        "built-up, bare/sand dunes, permanent water, herbaceous wetland) sampled over Denmark and Bornholm.",
        used_for=["Hex base land cover (forest, farmland, heath, wetland, urban, dunes)", "Land advisor & land lenses"],
    )

    def _fname(self, code: str) -> str:
        return f"ESA_WorldCover_10m_2021_v200_{code}_Map.tif"

    def fetch(self, force: bool = False) -> None:
        for code, _, _ in TILES:
            fn = self._fname(code)
            self.download(f"{BASE}/{fn}", fn, force=force, expect_binary=True)

    def process(self) -> dict:
        # Downsample each 3°×3° tile to a compact 600×600 grid (0.005° ≈ 550m N-S × 310m E-W)
        # by reading the pyramid overview closest to ~1125×1125 and stride-sampling, saving as
        # a compact numpy .npz in data/interim/ so world.py samples instantaneously.
        grid_n = 600
        tile_arrays = {}
        used = []
        for code, lon0, lat0 in TILES:
            fn = self._fname(code)
            used.append(fn)
            p = self.raw_dir / fn
            with tifffile.TiffFile(p) as tif:
                # Pick the smallest overview with width >= grid_n (fast! typically 1125×1125 or 2250×2250)
                chosen = tif.pages[0]
                for page in tif.pages:
                    if page.shape[0] >= grid_n and page.shape[1] >= grid_n:
                        chosen = page
                arr = chosen.asarray()
                h, w = arr.shape[:2]
                ys = np.linspace(0, h - 1, grid_n).astype(np.int32)
                xs = np.linspace(0, w - 1, grid_n).astype(np.int32)
                sub = arr[np.ix_(ys, xs)].astype(np.uint8)
                tile_arrays[code] = sub
                print(f"    {code}: read overview {h}×{w} → {grid_n}×{grid_n}")

        npz_path = self.raw_dir.parent.parent / "interim" / "_worldcover_tiles.npz"
        npz_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(npz_path, **tile_arrays)
        return {
            "vintage": "ESA WorldCover 2021 v200 (sampled ~300–550 m grid)",
            "_files": used,
            "npz": str(npz_path),
            "grid_n": grid_n,
            "tiles": [{"code": c, "lon0": lo, "lat0": la} for c, lo, la in TILES],
        }
