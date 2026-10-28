"""Carry an earlier submission's proof for each row that no named run verified."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from arena.package import _jsonl
from arena.submit.gates import cold_gate, static_gate
from arena.submit.select import LoadedRun, Selection, _checked


def load_previous(directory: Path) -> dict[str, dict]:
    """Rows of an earlier submission, keyed by benchmark name."""
    proofs = {}
    for row in _jsonl(directory / "proofs.jsonl"):
        if row.get("name") and isinstance(row.get("proof"), str):
            proofs[row["name"]] = row["proof"]
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    described = {}
    if isinstance(manifest, dict):
        for row in manifest.get("rows") or []:
            if isinstance(row, dict) and row.get("name"):
                described[row["name"]] = row
    return {name: {"proof": proof, **described.get(name, {})} for name, proof in proofs.items()}


def _recorded_proxy(carried: dict) -> object:
    """The proxy the cold result must agree with. A later submission stores both scores."""
    recorded = carried.get("recorded_proxy")
    if isinstance(recorded, (int, float)) and not isinstance(recorded, bool):
        return recorded
    return carried.get("proxy")


def _previous_runs(carried: dict) -> list[str]:
    runs = carried.get("contributing_runs")
    if isinstance(runs, list):
        return [run for run in runs if isinstance(run, str)]
    return [carried["run_id"]] if isinstance(carried.get("run_id"), str) else []


def _previous_row(theorem: str, carried: dict, cold: dict, run_ids: list[str]) -> dict:
    """A carried row. `contributing_run_ids` are the named runs on this theorem that left no
    candidate; the previous submission's own runs and spend ride along for the ceiling gate."""
    return {
        "name": theorem,
        "source": "previous",
        "proof": carried["proof"],
        "proof_id": carried.get("proof_id"),
        "graph_id": carried.get("graph_id"),
        "label": carried.get("label"),
        "run_id": carried.get("run_id"),
        "tokens": cold.get("tokens"),
        "heartbeats": cold.get("heartbeats"),
        "recorded_tokens": carried.get("tokens"),
        "recorded_heartbeats": carried.get("heartbeats"),
        "recorded_proxy": _recorded_proxy(carried),
        "proxy": cold.get("proxy"),
        "axes": cold.get("axes") or {},
        "passed": cold.get("passed") or {},
        "steps": [],
        "config": {},
        "directory": None,
        "source_versions": carried.get("pinned_sources") or [],
        "evaluator_sha256": None,
        "tool_call_id": None,
        "request_id": None,
        "turn": None,
        "contributing_run_ids": list(run_ids),
        "previous_run_ids": _previous_runs(carried),
        "previous_spend_usd": carried.get("spend_usd"),
        "code": carried.get("code"),
    }


def carry(
    selection: Selection,
    manifest: dict[str, dict],
    runs: list[LoadedRun],
    checker: Callable[[str, str], dict],
    previous: dict[str, dict],
    progress: Callable[[dict], None] | None,
) -> Selection:
    """Each missing row with an earlier proof is gated and cold-checked; it is kept or blocked.

    A missing row with no earlier proof stays missing.
    """
    rows, blocked, missing = list(selection.rows), list(selection.blocked), []
    for theorem in selection.missing:
        carried = previous.get(theorem)
        if carried is None:
            missing.append(theorem)
            continue
        benchmark = manifest[theorem]
        named = [run.run_id for run in runs if run.theorem == theorem and run.reason is None]
        shown = carried.get("graph_id") or carried.get("label")
        reasons = static_gate(benchmark, carried["proof"])
        if not reasons:
            if progress:
                progress({"row": theorem, "candidate": shown, "phase": "cold"})
            cold = _checked(checker, theorem, carried["proof"])
            cold["recorded_proxy"] = _recorded_proxy(carried)
            reasons = cold_gate(benchmark, cold)
        if reasons:
            if progress:
                progress({"row": theorem, "candidate": carried.get("graph_id"), "phase": "fail", "reasons": reasons})
            blocked.append(
                {
                    "row": theorem,
                    "candidate": carried.get("graph_id") or carried.get("proof_id"),
                    "proof_id": carried.get("proof_id"),
                    "label": carried.get("label"),
                    "reasons": reasons,
                }
            )
            continue
        rows.append(_previous_row(theorem, carried, cold, named))
    rows.sort(key=lambda row: row["name"])
    return Selection(rows, blocked, missing, selection.rejected)
