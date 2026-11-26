"""Cached downloads with provenance (SHA-256, bytes, timestamp, URL).

Uses curl so macOS system TLS trust works seamlessly across all public Danish
and European APIs without third-party Python dependencies.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .paths import RAW
from .store import atomic_write_text

USER_AGENT = "dkciv-visualizer/0.1 (open data pipeline)"
OFFLINE = False
RETRIES = 3
BACKOFF = 2.0


class OfflineError(RuntimeError):
    """A network request was needed while running with --offline."""


class UnexpectedContentError(RuntimeError):
    """The server answered with unexpected content."""


def manifest_path(source_id: str) -> Path:
    return RAW / source_id / "manifest.json"


def read_manifest(source_id: str) -> dict:
    p = manifest_path(source_id)
    return json.loads(p.read_text()) if p.exists() else {}


def _hash_file(p: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with open(p, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def _curl_to(
    url: str,
    tmp: Path,
    timeout: int,
    headers: dict | None = None,
    post_json: dict | None = None,
    http11: bool = False,
) -> tuple[str, int]:
    cmd = ["curl", "-fsSL", "--max-time", str(timeout), "-A", USER_AGENT]
    if http11:
        cmd.append("--http1.1")
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    if post_json is not None:
        cmd += ["-X", "POST", "-H", "Content-Type: application/json", "-d", json.dumps(post_json)]
    cmd += ["-o", str(tmp), url]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"curl failed ({res.returncode}) for {url}: {res.stderr.strip()[:240]}")
    return _hash_file(tmp)


def _download_with(
    source_id: str,
    url: str,
    rel_path: str,
    attempt: Callable[[Path], tuple[str, int]],
    *,
    force: bool,
    note: str = "",
    extra: dict | None = None,
) -> Path:
    dest = RAW / source_id / rel_path
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest
    if OFFLINE:
        raise OfflineError(f"--offline: {source_id}/{rel_path} is not cached ({url})")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    print(f"    ↓ {url}{note}")
    for n in range(1, RETRIES + 1):
        try:
            sha, size = attempt(tmp)
            if size == 0:
                raise RuntimeError(f"empty response from {url}")
            break
        except BaseException as exc:
            tmp.unlink(missing_ok=True)
            if n == RETRIES:
                raise
            wait = BACKOFF * 2 ** (n - 1)
            print(f"      attempt {n} failed ({exc}); retrying in {wait:g}s")
            time.sleep(wait)
    tmp.replace(dest)

    manifest = read_manifest(source_id)
    manifest[rel_path] = {
        "url": url,
        "sha256": sha,
        "bytes": size,
        "retrieved": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **(extra or {}),
    }
    atomic_write_text(manifest_path(source_id), json.dumps(manifest, indent=2, sort_keys=True))
    print(f"      {size / 1e6:.2f} MB")
    return dest


def download(
    source_id: str,
    url: str,
    rel_path: str,
    *,
    force: bool = False,
    timeout: int = 300,
    headers: dict | None = None,
    expect_binary: bool = False,
    http11: bool = False,
) -> Path:
    return _download_with(
        source_id,
        url,
        rel_path,
        lambda tmp: _curl_to(url, tmp, timeout, headers=headers, http11=http11),
        force=force,
    )


def download_post_json(
    source_id: str,
    url: str,
    payload: dict,
    rel_path: str,
    *,
    force: bool = False,
    timeout: int = 180,
    headers: dict | None = None,
) -> Path:
    """POST JSON payload (e.g. StatBank Denmark /v1/data) and cache with provenance."""
    return _download_with(
        source_id,
        url,
        rel_path,
        lambda tmp: _curl_to(url, tmp, timeout, headers=headers, post_json=payload),
        force=force,
        note=f" [POST {payload.get('table', '')}]",
        extra={"table": payload.get("table")} if "table" in payload else None,
    )


def discard(source_id: str, rel_path: str) -> None:
    (RAW / source_id / rel_path).unlink(missing_ok=True)
    manifest = read_manifest(source_id)
    if manifest.pop(rel_path, None) is not None:
        atomic_write_text(manifest_path(source_id), json.dumps(manifest, indent=2, sort_keys=True))
