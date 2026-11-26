"""Auto-discover every Source subclass in pipeline/sources/*.py."""

from __future__ import annotations

import importlib
import inspect
import pkgutil

from ..core.source import Source


def _discover() -> list[Source]:
    found: list[Source] = []
    for modinfo in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if modinfo.name.startswith("_"):
            continue
        mod = importlib.import_module(f"{__name__}.{modinfo.name}")
        for _, obj in inspect.getmembers(mod, inspect.isclass):
            if issubclass(obj, Source) and obj is not Source and hasattr(obj, "info"):
                found.append(obj())
    found.sort(key=lambda s: s.id)
    return found


SOURCES: list[Source] = _discover()
BY_ID: dict[str, Source] = {s.id: s for s in SOURCES}
