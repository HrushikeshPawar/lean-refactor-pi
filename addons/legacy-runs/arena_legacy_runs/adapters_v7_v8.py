"""Adapters that let the readers in this package open run directories from before the v10 run schema.

The core refuses an unstamped run (`run_schema` missing from run-config.json). An adapter builds a throwaway
overlay directory beside nothing in `runs/`: large files are symlinks to the original, and the files a reader may
write (cost.json, control.jsonl, locks) are copies, so an old run is never modified. The overlay carries the v10
shape: a stamped run-config.json with `limit_usd`, ledger rows keyed `proof_id` / `kind`, stamped check ids.

Eras:
  v8  has control.jsonl (shared accounting). Unstamped config, `candidate_id` / `type` ledger rows, soft/hard cap keys.
  v7  has no control.jsonl: spend is the sum of cost-ledger.jsonl settle rows (summary.cost_report_from_ledger).
"""

from __future__ import annotations

import json
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from arena.run_dir import RUN_SCHEMA

COPIED = ("control.jsonl", "cost.json", "cost-ledger.jsonl", "submission.json", "state.json")
SKIPPED_SUFFIXES = (".lock",)
SKIPPED = ("summary.json", "summary.txt", "stop-reason.txt", "result.json")
CAP_KEYS = ("limit_usd", "soft_cap_usd", "hard_cap_usd")


def _read_config(path: Path) -> dict:
    try:
        value = json.loads((path / "run-config.json").read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def require_schema(path: Path) -> str | None:
    """The run's stamped `run_schema`, or None for an unstamped (pre-v10) run directory."""
    value = _read_config(Path(path)).get("run_schema")
    return value if isinstance(value, str) and value else None


def era_of(path: Path) -> str:
    if require_schema(path) is not None:
        return "v10"
    return "v8" if (Path(path) / "control.jsonl").is_file() else "v7"


def limit_usd(config: dict) -> float | None:
    """`limit_usd`, or the `soft_cap_usd` / `hard_cap_usd` v7 and earlier said instead."""
    for key in CAP_KEYS:
        if config.get(key):
            return config[key]
    return None


def check_id(row: dict) -> str:
    """Pre-v8 verification rows have no `check_id`; the identity was synthesized from job and evaluation ids."""
    return row.get("check_id") or f"legacy:{row.get('job_id')}:{row.get('evaluation_id')}"


def normalize_row(row: dict) -> dict:
    """One ledger row in the v10 shape: `candidate_id` -> `proof_id`, `type or kind` -> `kind`, legacy check ids."""
    out = dict(row)
    if "proof_id" not in out and out.get("candidate_id"):
        out["proof_id"] = out["candidate_id"]
    if "kind" not in out and out.get("type"):
        out["kind"] = out["type"]
    if out.get("kind") == "verification" and not out.get("check_id"):
        out["check_id"] = check_id(out)
    return out


def _normalized_ledger(path: Path) -> str:
    lines = []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            lines.append(json.dumps(normalize_row(row)))
    return "\n".join(lines) + ("\n" if lines else "")


def _overlay(source: Path, target: Path, era: str) -> None:
    target.mkdir()
    for entry in source.iterdir():
        name = entry.name
        if name in SKIPPED or name.endswith(SKIPPED_SUFFIXES) or name == "run-config.json" or name == "ledger.jsonl":
            continue
        if name in COPIED and entry.is_file():
            shutil.copyfile(entry, target / name)
        else:
            (target / name).symlink_to(entry.resolve())
    config = _read_config(source)
    config["run_schema"] = RUN_SCHEMA
    config["limit_usd"] = limit_usd(config)
    if era == "v7" and config["limit_usd"] is None:
        config["limit_usd"] = 0
    (target / "run-config.json").write_text(json.dumps(config))
    ledger = source / "ledger.jsonl"
    if ledger.is_file():
        (target / "ledger.jsonl").write_text(_normalized_ledger(ledger))


@contextmanager
def adapted(path: Path) -> Iterator[Path]:
    """A directory the core readers accept: the run itself when stamped, else an overlay named like the run."""
    path = Path(path)
    if not path.is_dir():
        raise FileNotFoundError(f"no run directory: {path}")
    era = era_of(path)
    if era == "v10":
        yield path
        return
    with tempfile.TemporaryDirectory(prefix="arena-legacy-") as root:
        target = Path(root) / path.name
        _overlay(path, target, era)
        yield target
