"""NOAA ETOPO1 global relief model (full 1-arcminute resolution) over Denmark & surrounding seas."""

from __future__ import annotations

import csv

from ..core.source import Source, SourceInfo

STRIDE = 1  # full 1 arc-minute (~1.8 km N-S, ~1.0 km E-W at 56°N) — crisp topography & bathymetry
LAT, LON = (53.8, 58.6), (6.5, 16.5)
URL = (
    "https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv"
    f"?altitude%5B({LAT[0]}):{STRIDE}:({LAT[1]})%5D%5B({LON[0]}):{STRIDE}:({LON[1]})%5D"
)
FILE = f"etopo_dk_lat{LAT[0]}_{LAT[1]}_lon{LON[0]}_{LON[1]}_s{STRIDE}.csv"


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="ETOPO1 global relief & bathymetry model",
        publisher="NOAA National Centers for Environmental Information (via ERDDAP)",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="Public domain (U.S. Government work)",
        description="Full 1-arcminute (~1–1.8 km) elevation and bathymetry across Denmark, Bornholm, the North Sea, "
        "Skagerrak, Kattegat, Belt Seas, Øresund and the Baltic Sea.",
        used_for=["Terrain relief (lowlands, glacial moraine hills, ridges)", "Hill-shading", "Sea depth & coastal shelves"],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(URL, FILE, force=force)

    def process(self) -> dict:
        lat, lon, alt = [], [], []
        with open(self.raw_dir / FILE, newline="", encoding="utf-8") as f:
            rows = csv.reader(f)
            next(rows), next(rows)  # header + units
            for la, lo, al in rows:
                if al == "NaN":
                    continue
                lat.append(round(float(la), 4))
                lon.append(round(float(lo), 4))
                alt.append(int(round(float(al))))
        print(f"    {len(alt):,} ETOPO1 points (min={min(alt)}m, max={max(alt)}m)")
        return {
            "vintage": "ETOPO1, full 1 arc-minute (~1–1.8 km spacing)",
            "_files": [FILE],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
