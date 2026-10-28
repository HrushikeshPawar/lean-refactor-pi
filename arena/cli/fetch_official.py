"""Download the organizer files the harness reads, at the revisions pinned in pyproject.toml."""

from __future__ import annotations

import hashlib
import re
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FETCH_COMMAND = "uv run arena fetch-official"
SPACE = "arena-space"
_REVISION = re.compile(r"[0-9A-Za-z][0-9A-Za-z._-]{0,99}")


def load_pins(root: Path = ROOT) -> dict[str, dict]:
    """The `[tool.arena.pins.<repo>]` tables: repo URL, revision and per-file sha256."""
    pins = tomllib.loads((root / "pyproject.toml").read_text())["tool"]["arena"]["pins"]
    return {name: table for name, table in pins.items() if isinstance(table, dict)}


def raw_url(repo: str, revision: str, path: str) -> str:
    if repo.startswith("https://github.com/"):
        return f"{repo.replace('https://github.com/', 'https://raw.githubusercontent.com/')}/{revision}/{path}"
    return f"{repo}/resolve/{revision}/{path}"


def _download(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"download failed for {url}: {error}") from error


def _store(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    partial.write_bytes(data)
    partial.replace(target)


def execute(revision: str | None = None, root: Path = ROOT) -> int:
    if revision is not None and not _REVISION.fullmatch(revision):
        raise SystemExit(f"invalid --revision {revision!r}")
    pins = load_pins(root)
    failures = 0
    for name, table in pins.items():
        if revision is not None and name != SPACE:
            continue
        pinned = revision is None or revision == table["revision"]
        rev = revision or table["revision"]
        print(f"{name} @ {rev}" + ("" if pinned else " (NOT the pinned revision: hashes are printed, not verified)"))
        for path, expected in table["files"].items():
            target = root / "vendor" / name / path
            if pinned and target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
                print(f"  ok       {path} {expected} (already present)")
                continue
            data = _download(raw_url(table["repo"], rev, path))
            actual = hashlib.sha256(data).hexdigest()
            if pinned and actual != expected:
                print(f"  MISMATCH {path} got {actual}, pinned {expected}")
                failures += 1
                continue
            _store(target, data)
            print(f"  {'verified' if pinned else 'unverified'} {path} {actual}")
    return 1 if failures else 0
