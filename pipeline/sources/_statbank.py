"""Shared StatBank Denmark (api.statbank.dk/v1/data) CSV fetch & parse utilities."""

from __future__ import annotations

import csv
from pathlib import Path

STATBANK_DATA_URL = "https://api.statbank.dk/v1/data"


def statbank_payload(table: str, variables: dict[str, list[str]], lang: str = "en", fmt: str = "BULK") -> dict:
    return {
        "table": table,
        "format": fmt,
        "lang": lang,
        "valuePresentation": "Code",
        "variables": [{"code": k, "values": v} for k, v in variables.items()],
    }


def fetch_statbank(
    source, table: str, variables: dict[str, list[str]], filename: str, *, force: bool = False, fmt: str = "BULK"
) -> Path:
    payload = statbank_payload(table, variables, fmt=fmt)
    return source.download_post_json(STATBANK_DATA_URL, payload, filename, force=force)


def read_statbank_csv(path: Path) -> list[dict[str, str]]:
    """Read StatBank semicolon-delimited UTF-8 CSV into list of row dicts (normalizing TID -> Tid)."""
    rows: list[dict[str, str]] = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for r in reader:
            if "TID" in r and "Tid" not in r:
                r["Tid"] = r["TID"]
            rows.append(r)
    return rows


def parse_num(val: str | None) -> float | None:
    if val is None:
        return None
    s = val.strip()
    if not s or s in ("..", "...", "-", "–", "null", "NaN"):
        return None
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None
