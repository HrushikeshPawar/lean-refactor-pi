"""Repairs that let a resume start: each known blocker is fixed before the run starts and logged.

Every repair appends a row to the run's `repairs.jsonl`; `repair_run` returns the repairs made and the blockers
that remain (a run with a remaining blocker is skipped by the campaign, never the campaign itself)."""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import time
from pathlib import Path

from arena import orchestration, run_control
from arena.recovery_usage import jsonl_rows, retained_evidence
from arena.run_dir import open_run
from arena.skill import skill_hash

REPAIRS = "repairs.jsonl"
_LEDGERS = ("cost-ledger.jsonl", "cost-journal.jsonl")


def _stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def _log(directory: Path, repair: dict) -> dict:
    with (directory / REPAIRS).open("a") as stream:
        stream.write(json.dumps({"time": time.time(), **repair}, ensure_ascii=False) + "\n")
    return repair


def effective_limit(recorded: float | None, requested: float | None) -> float | None:
    """A resume never runs under a limit below the run's recorded one."""
    if recorded is None or requested is None:
        return requested if recorded is None else recorded
    return max(recorded, requested)


def fix_limit(directory: Path, requested: float | None) -> list[dict]:
    recorded = open_run(directory).limit_usd
    if recorded is None or requested is None or requested >= recorded:
        return []
    return [_log(directory, {"repair": "limit", "requested": requested, "used": recorded})]


def fix_skill_hash(directory: Path) -> list[dict]:
    path = directory / "run-config.json"
    data = json.loads(path.read_text())
    old = (data.get("skill") or {}).get("sha256")
    new = skill_hash()
    if not old or old == new:
        return []
    backup = path.with_name(f"run-config.json.bak-{_stamp()}")
    shutil.copy2(path, backup)
    data["skill"]["sha256"] = new
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)
    return [_log(directory, {"repair": "skill_hash", "old": old, "new": new, "backup": backup.name})]


def _process_exists(*tokens: str) -> bool:
    """True when a live process of this user carries one of the tokens in its command line or environment."""
    needles = [token.encode() for token in tokens if token]
    me = os.getpid()
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == me:
            continue
        for name in ("cmdline", "environ"):
            try:
                blob = (entry / name).read_bytes()
            except OSError:
                continue
            if any(needle in blob for needle in needles):
                return True
    return False


def fix_not_spawned(directory: Path) -> list[dict]:
    """Close a worker ownership left at phase=intent with no pid and no process: the spawn never happened."""
    repairs = []
    for delegation in orchestration._delegations(directory):
        if not orchestration._activation_view(directory, delegation)["occupies_slot"]:
            continue
        rows = orchestration._ownership_rows(directory, delegation["activation_id"])
        if not rows or rows[-1].get("phase") != "intent" or rows[-1].get("pid"):
            continue
        if _process_exists(delegation["activation_id"], delegation["job_id"]):
            continue
        last = rows[-1]
        with run_control.control_lock(directory):
            orchestration._append_ownership(
                directory, delegation, phase="not_spawned", generation=last.get("generation"),
                session_path=last.get("session_path"),
            )
        repairs.append(_log(directory, {"repair": "not_spawned", "activation_id": delegation["activation_id"],
                                        "job_id": delegation["job_id"]}))
    return repairs


def fix_trace_request_ids(directory: Path) -> list[dict]:
    """A trace-journal response row whose request_id disagrees with the cost ledger's evidence for the same
    response id gets the ledger's request id."""
    ledger: dict[str, set[str]] = {}
    for name in _LEDGERS:
        for row in jsonl_rows(directory / name):
            if row.get("kind") == "usage_evidence" and isinstance(row.get("response_id"), str) and isinstance(row.get("request_id"), str):
                ledger.setdefault(row["response_id"], set()).add(row["request_id"])
    path = directory / "trace-journal.jsonl"
    if not ledger or not path.is_file():
        return []
    lines, fixed = [], []
    for line in path.read_text().splitlines(keepends=True):
        try:
            row = json.loads(line) if line.strip() else None
        except ValueError:
            row = None
        wanted = ledger.get(row.get("response_id")) if isinstance(row, dict) and row.get("kind") == "response" else None
        if wanted and len(wanted) == 1 and row.get("request_id") not in wanted:
            fixed.append({"response_id": row["response_id"], "old": row.get("request_id"), "new": next(iter(wanted))})
            row["request_id"] = next(iter(wanted))
            line = json.dumps(row, ensure_ascii=False) + "\n"
        lines.append(line)
    if not fixed:
        return []
    backup = path.with_name(f"trace-journal.jsonl.bak-{_stamp()}")
    shutil.copy2(path, backup)
    path.write_text("".join(lines))
    return [_log(directory, {"repair": "trace_request_id", "backup": backup.name, **item}) for item in fixed]


def fix_tools_in_flight(directory: Path) -> list[dict]:
    marks = directory / "tools-in-flight"
    before = len(list(marks.glob("*"))) if marks.is_dir() else 0
    if not before:
        return []
    run_control.wait_tools_in_flight(directory, 0)
    left = len(list(marks.glob("*")))
    if left == before:
        return []
    return [_log(directory, {"repair": "tools_in_flight", "cleared": before - left, "live": left})]


def remaining_blockers(directory: Path) -> list[str]:
    """What would still hold the coordinator's recovery gate, read-only."""
    reasons = []
    for delegation in orchestration._delegations(directory):
        if not orchestration._activation_view(directory, delegation)["occupies_slot"]:
            continue
        rows = orchestration._ownership_rows(directory, delegation["activation_id"])
        if rows and rows[-1].get("phase") == "intent" and not rows[-1].get("pid"):
            reasons.append(f"worker {delegation['activation_id']} (job {delegation['job_id']}) ownership stuck at intent: a process for it exists")
    _journals, sessions = retained_evidence(directory)
    for row in sessions:
        if row.get("recovery_issue"):
            detail = {key: value for key, value in row.items() if key != "recovery_issue"}
            reasons.append(f"{row['recovery_issue']} {json.dumps(detail, sort_keys=True)}")
    return reasons


def repair_run(directory: Path, requested_limit: float | None = None) -> tuple[list[dict], list[str]]:
    """Apply every repair to a stopped run; returns (repairs made, remaining blockers). A run another process
    is coordinating is left alone."""
    directory = Path(directory)
    owner = (directory / "coordinator.lock").open("a")
    try:
        try:
            fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return [], ["run is live: another coordinator holds it"]
        repairs = []
        for step in (
            lambda: fix_limit(directory, requested_limit),
            lambda: fix_skill_hash(directory),
            lambda: fix_tools_in_flight(directory),
            lambda: fix_not_spawned(directory),
            lambda: fix_trace_request_ids(directory),
        ):
            repairs += step()
        return repairs, remaining_blockers(directory)
    finally:
        owner.close()


def describe(repairs: list[dict]) -> str:
    return "; ".join(
        f"{item['repair']}(" + ", ".join(f"{key}={str(value)[:24]}" for key, value in item.items() if key not in ("repair", "time", "backup")) + ")"
        for item in repairs
    )
