"""Validate web/data/*.json against the dkciv data contracts and report data quality."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .core.paths import INTERIM, WEB_DATA

REQUIRED = ["world.json", "cities.json", "states.json", "nation.json", "lenses.json", "sources.json"]
OPTIONAL = ["resources.json", "counties.json", "citizens.json", "districts.json", "infrastructure.json", "trade.json", "military.json", "wonders.json", "disasters.json", "science.json", "society.json"]


def main(web_dir: Path = WEB_DATA) -> int:
    fails, warns, passes = 0, 0, 0

    def ok(msg):
        nonlocal passes
        passes += 1
        print(f"  PASS  {msg}")

    def warn(msg):
        nonlocal warns
        warns += 1
        print(f"  WARN  {msg}")

    def fail(msg):
        nonlocal fails
        fails += 1
        print(f"  FAIL  {msg}")

    print("\n[dkciv contract check]")
    docs = {}
    for fn in REQUIRED + OPTIONAL:
        p = web_dir / fn
        if not p.exists():
            (fail if fn in REQUIRED else warn)(f"{fn}: missing")
            continue
        docs[fn] = json.loads(p.read_text(encoding="utf-8"))

    w = docs.get("world.json")
    if not w:
        return 1
    g = w["grid"]
    n = g["cols"] * g["rows"]
    owner = w["owner"]
    dk_cells = sum(1 for o in owner if o >= 0)
    for_cells = sum(1 for o in owner if o == -2)
    if len(owner) != n or len(w["water"]) != n or len(w["cover"]) != n or len(w["elev"]) != n:
        fail("world.json: per-cell array length mismatch")
    else:
        ok(f"world.json: {g['cols']}×{g['rows']} grid (R={g['radius']}km), {dk_cells:,} DK hexes, {for_cells:,} neighbour hexes, {len(w['states'])} provinces, {len(w['counties'])} kommuner, {len(w['rivers'])} rivers")

    # Check water/owner agreement
    wet_land = sum(1 for o, wt in zip(owner, w["water"]) if o != -1 and wt != 0)
    dry_water = sum(1 for o, wt in zip(owner, w["water"]) if o == -1 and wt == 0)
    if wet_land or dry_water:
        fail(f"world.json: owner/water mismatch ({wet_land} wet land, {dry_water} dry water)")
    else:
        ok("world.json: owner/water arrays consistent across all cells")

    # Check cities
    cities = docs.get("cities.json") or []
    caps = [c["name"] for c in cities if c.get("capital")]
    if len(caps) != 1:
        fail(f"cities.json: expected 1 capital, got {caps}")
    bad_cells = [c["name"] for c in cities if not (0 <= c["cell"] < n and owner[c["cell"]] >= 0)]
    if bad_cells:
        fail(f"cities.json: cities on non-land cells: {bad_cells[:5]}")
    else:
        ok(f"cities.json: {len(cities)} Danish cities (capital: {caps[0]}), total pop={sum(c['population'] for c in cities):,}")

    # Check states
    states = docs.get("states.json") or []
    if len(states) != len(w["states"]):
        fail(f"states.json: {len(states)} states != {len(w['states'])} world states")
    else:
        ok(f"states.json: {len(states)} provinces (Landsdele), total GDP={sum(s['gdp'] or 0 for s in states)/1e12:.2f}T DKK")

    # Check lenses + population conservation
    lenses = docs.get("lenses.json") or {}
    l_list = lenses.get("lenses", [])
    bad_l = [l["id"] for l in l_list if len(l["values"]) != n]
    if bad_l:
        fail(f"lenses.json: bad length for {bad_l}")
    else:
        ok(f"lenses.json: {len(l_list)} lenses across {len(lenses.get('groups', []))} groups")

    dens = next((l for l in l_list if l["id"] == "density"), None)
    w_int = json.loads((INTERIM / "_world.json").read_text())["data"] if (INTERIM / "_world.json").exists() else None
    if dens and w_int:
        hex_area = 1.5 * math.sqrt(3) * g["radius"] ** 2
        samples = w_int["county_samples"]
        tot_p = 0.0
        for i, v in enumerate(dens["values"]):
            if v is None or owner[i] < 0:
                continue
            ls = sum(1 for m in samples[i] if m >= 0) / len(samples[i]) if samples[i] else 1.0
            tot_p += v * hex_area * max(ls, 1 / 7)
        nat_pop = docs["nation.json"]["nation"]["population"]
        ratio = tot_p / nat_pop
        (ok if abs(ratio - 1) <= 0.03 else warn)(f"density conservation: {tot_p/1e6:.2f}M vs DK total {nat_pop/1e6:.2f}M ({ratio:.2%})")

    # Check optional files
    for fn in OPTIONAL:
        d = docs.get(fn)
        if not d:
            continue
        if fn == "counties.json":
            ok(f"counties.json: {len(d['rows'])} municipalities × {len(d['columns'])} columns")
        elif fn == "resources.json":
            ok(f"resources.json: {len(d['types'])} types, {len(d['items'])} resource sites")
        elif fn == "citizens.json":
            ok(f"citizens.json: {len(d['cities'])} cities with citizen figure rows")
        elif fn == "districts.json":
            ok(f"districts.json: {len(d['cities'])} cities, {len(d['catalog'])} district types")
        elif fn == "infrastructure.json":
            ok(f"infrastructure.json: {len(d['roads'])} road links, {len(d['rail'])} rail links, {len(d['ports'])} ports, {len(d['airports'])} airports")
        elif fn == "trade.json":
            ok(f"trade.json: {len(d['zones'])} province zones, {len(d['routes'])} freight routes")
        elif fn == "military.json":
            ok(f"military.json: {len(d['installations'])} installations, {len(d['ranges'])} ranges")
        elif fn == "wonders.json":
            ok(f"wonders.json: {len(d['wonders'])} Danish wonders")
        elif fn == "disasters.json":
            ok(f"disasters.json: {d['noaa']['national']['events']} stormflod & extreme weather events")
        elif fn == "science.json":
            ok(f"science.json: {len(d['institutions'])} OpenAlex institutions, {d['national']['works_annual_avg']:,} works/yr, {d['national']['phds']:,} PhDs")
        elif fn == "society.json":
            ok(f"society.json: {d['crime']['national']['criminal_code']:,} crimes, {d['livestock']['national']['pigs']:,} pigs, {len(d['facts'])} curated real facts")

    # Sources
    srcs = docs.get("sources.json") or []
    n_files = sum(len(s.get("files", [])) for s in srcs)
    ok(f"sources.json: {len(srcs)} data sources, {n_files} provenance-tracked raw files")

    print(f"\nSummary: {passes} PASS, {warns} WARN, {fails} FAIL")
    return 1 if fails else 0
