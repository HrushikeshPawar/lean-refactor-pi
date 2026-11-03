"""`arena bench check`: day-one check of a benchmark file before any run is launched."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from arena import engine, scoring

ROOT = Path(__file__).resolve().parents[2]
WORKSPACES_TSV = ROOT / "benchmark/derived/workspaces.tsv"
DEFAULT_GB = 30.0  # disk assumed for a source with no provisioned workspace to measure
GB = 1024**3


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def reference_names(rows: list[dict]) -> set[str]:
    """Rows whose published denominators a run can read: the same lookup scoring uses (final leaderboard file, then the organizers' heartbeats)."""
    names = set()
    for row in rows:
        try:
            scoring.reference(row["name"])
        except (KeyError, OSError, ValueError):
            continue
        names.add(row["name"])
    return names


def known_triples(path: Path) -> set[tuple[str, str, str]]:
    if not path.is_file():
        return set()
    cells = (line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return {(c[0], c[1], c[2]) for c in cells if len(c) >= 3}


def tree_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file() and not p.is_symlink())


def estimate_gb(source: str, workspaces: Path) -> tuple[float, str]:
    """Disk for a new workspace of `source`: the size of an existing one of that source, else the default."""
    for path in sorted(workspaces.glob(f"{source}-*")) if workspaces.is_dir() else []:
        if path.is_dir():
            return tree_size(path) / GB, f"measured {path.name}"
    return DEFAULT_GB, "default"


def check(
    rows: list[dict], heartbeats: set[str], known: set[tuple[str, str, str]], workspaces: Path, free_bytes: int
) -> tuple[list[str], bool]:
    lines, ok = [], True
    seen: set[str] = set()
    for row in rows:
        name = row.get("name", "<no name>")
        problems = []
        if not row.get("statement"):
            problems.append("no statement")
        length = row.get("proof_length")
        if not isinstance(length, int) or length <= 0:
            problems.append("proof_length not positive")
        if name not in heartbeats:
            problems.append("no heartbeat denominator")
        if name in seen:
            problems.append("duplicate name")
        seen.add(name)
        ok &= not problems
        lines.append(f"{'FAIL' if problems else 'ok  '} {name}" + (f"  [{'; '.join(problems)}]" if problems else ""))
    needed = sorted({(row["source"], v, c) for row in rows if "version_info" in row for v, c in engine.versions(row)})
    missing = [triple for triple in needed if triple not in known]
    total = 0.0
    if missing:
        lines.append("missing from workspaces.tsv: source, version, commit, disk")
        for source, version, commit in missing:
            gb, how = estimate_gb(source, workspaces)
            total += gb
            lines.append(f"  {source}\t{version}\t{commit[:12]}\t{gb:.1f} GB ({how})")
    free = free_bytes / GB
    fits = total <= free
    ok &= not missing and fits
    lines.append(
        f"{'GO' if ok else 'NO-GO'}: {len(rows)} rows, {len(needed)} versions needed, {len(missing)} missing, "
        f"{total:.1f} GB needed vs {free:.1f} GB free"
    )
    return lines, ok


def execute() -> int:
    path = engine.benchmark_path()
    rows = read_rows(path)
    lines, ok = check(
        rows,
        reference_names(rows),
        known_triples(WORKSPACES_TSV),
        ROOT / "workspaces",
        shutil.disk_usage(ROOT).free,
    )
    print(f"benchmark: {path}")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(execute())
