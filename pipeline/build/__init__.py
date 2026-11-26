"""Auto-discover builders in pipeline/build/*.py and sort topologically by REQUIRES/PRODUCES."""

from __future__ import annotations

import importlib
import pkgutil
from types import ModuleType


def _discover() -> dict[str, ModuleType]:
    raw: dict[str, ModuleType] = {}
    for modinfo in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if modinfo.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{__name__}.{modinfo.name}")
        if hasattr(mod, "build") and hasattr(mod, "REQUIRES") and hasattr(mod, "PRODUCES"):
            raw[modinfo.name] = mod

    producer = {out: name for name, mod in raw.items() for out in mod.PRODUCES}
    ordered: dict[str, ModuleType] = {}
    visiting: set[str] = set()

    def visit(name: str) -> None:
        if name in ordered:
            return
        if name in visiting:
            raise RuntimeError(f"cyclic builder dependency involving {name}")
        visiting.add(name)
        for req in getattr(raw[name], "REQUIRES", []):
            up = producer.get(req)
            if up:
                visit(up)
        visiting.remove(name)
        ordered[name] = raw[name]

    normal = [n for n, m in raw.items() if not getattr(m, "RUN_LAST", False)]
    last = [n for n, m in raw.items() if getattr(m, "RUN_LAST", False)]
    for n in normal + last:
        visit(n)
    return ordered


BUILDERS: dict[str, ModuleType] = _discover()
