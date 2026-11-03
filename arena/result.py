"""`result.json`: the small record a run leaves in its directory when it ends; campaign tables and the final lines read it."""

from __future__ import annotations

import json
from pathlib import Path

from arena.run_control import read_state, run_threshold
from arena.run_dir import open_run

RESULT = "result.json"


def _read(path: Path) -> dict:
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def build_result(directory: Path, stop_reason: str | None = None) -> dict:
    """The run's outcome from its control ledger, run-config.json and submission.json.

    `stop_reason` is the runner's own reason (interrupted, lean_unhealthy); it wins over the ledger's."""
    config = open_run(directory)
    state = read_state(directory)
    answer = _read(directory / "submission.json")
    best = None
    if answer.get("candidate"):
        best = {
            "candidate": answer["candidate"],
            "proof_id": answer.get("proof_id"),
            "score": answer.get("proxy"),
            "tokens": answer.get("tokens"),
            "heartbeats": answer.get("heartbeats"),
            "toolchains": answer.get("toolchains"),  # passed on every listed toolchain, unchecked, or single
        }
    submission = directory / "submission.lean"
    return {
        "run_schema": config.run_schema,
        "theorem": config.theorem,
        "stop_reason": stop_reason or state.get("stop_reason") or "model_stopped",
        "spent_usd": float(state["total"]),
        "limit_usd": float(run_threshold(directory)),
        "best": best,
        "submission": str(submission) if best and submission.is_file() else None,
    }


def write_result(directory: Path, stop_reason: str | None = None) -> dict:
    result = build_result(directory, stop_reason)
    (directory / RESULT).write_text(json.dumps(result, indent=2) + "\n")
    return result


def read_result(directory: Path) -> dict | None:
    return _read(directory / RESULT) or None


def render_lines(result: dict) -> str:
    best = result["best"]
    answer = (
        f"{best['candidate']} proxy {best['score']} ({best['tokens']} tok, {best['heartbeats']} HB)"
        if best
        else "none (the original proof stands)"
    )
    return (
        f"{result['theorem']}: stop {result['stop_reason']}\n"
        f"Spent ${result['spent_usd']:.6f} of the ${result['limit_usd']:.2f} limit\n"
        f"Submission: {answer}\n"
    )
