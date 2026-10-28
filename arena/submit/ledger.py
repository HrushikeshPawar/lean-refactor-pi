"""Provenance ledger: every charged call of every contributing run, and the $3 gate."""

from __future__ import annotations

from pathlib import Path

from arena.package import _json, _jsonl, attempts, trace_ids


def _turn(row: dict) -> int | None:
    """The turn that created the candidate: the row's own, else the trace journal's tool call it names."""
    if isinstance(row.get("turn"), int) and not isinstance(row.get("turn"), bool):
        return row["turn"]
    directory, call = row.get("directory"), row.get("tool_call_id")
    if not directory or not call:
        return None
    for event in _jsonl(Path(directory) / "trace-journal.jsonl"):
        if event.get("kind") == "tool_call" and event.get("tool_call_id") == call and isinstance(event.get("turn"), int):
            return event["turn"]
    return None


def _settled_usd(spent: dict) -> float:
    """Sum of settle rows. The reconciled session total is reported beside it and is not this sum."""
    return round(sum(float(row.get("usd") or 0) for row in spent.get("settles") or []), 6)


def _provider(model: object) -> str | None:
    """The models.yaml provider of a model name, None when the name is unknown."""
    from arena import models

    try:
        config = models.load()
    except models.ModelConfigError:
        return None
    entry = (config.get("models") or {}).get(model)
    return None if entry is None else entry.get("provider", config["provider"])


def _lane(path: object) -> str | None:
    """The last component of the lane agent-dir path; never the directory's contents."""
    return Path(path).name if isinstance(path, str) and path else None


def _calls(run_ids: list[str], runs_root: Path, selected: str | None, donors: set[str]) -> tuple[list[dict], float]:
    """One entry per run. A run that gave a step to the final hybrid is a donor, not discarded."""
    rows, total = [], 0.0
    for run_id in run_ids:
        directory = runs_root / run_id
        spent = attempts(directory)
        settled = _settled_usd(spent)
        total += settled
        config = _json(directory / "run-config.json")
        donor = run_id != selected and run_id in donors
        call = {
            "run_id": run_id,
            "model": config.get("model"),
            "provider": _provider(config.get("model")),
            "worker_model": config.get("worker_model"),
            "worker_provider": _provider(config.get("worker_model")),
            "agent_dir": _lane(config.get("agent_dir")),
            "selected_run": run_id == selected,
            "discarded": run_id != selected and not donor,
            "settled_usd": settled,
            "total_usd": round(float(spent["total_usd"]), 6),
            "retries": spent["retries"],
            "attempts": spent["settles"],
        }
        if donor:
            call["donor"] = True
        rows.append(call)
    return rows, round(total, 6)


def unlisted_runs(theorem: str, named: set[str], runs_root: Path) -> dict[str, float]:
    """Spend of other on-disk runs of `theorem`. Informational unless `--discover`."""
    found = {}
    if not runs_root.is_dir():
        return found
    for path in sorted(runs_root.glob("*/run-config.json")):
        config = _json(path)
        if config.get("theorem") != theorem:
            continue
        run_id = path.parent.name
        if run_id in named:
            continue
        found[run_id] = _settled_usd(attempts(path.parent))
    return found


def _code(row: dict) -> dict | None:
    if row.get("source") == "previous" and isinstance(row.get("code"), dict):
        return row["code"]
    code = (row.get("config") or {}).get("code")
    return code if isinstance(code, dict) else None


def _carried(row: dict, runs_root: Path) -> tuple[list[str], float | None, str | None]:
    """A carried row's earlier spend: re-summed from its runs when they are all still on disk,
    else the spend recorded in the previous manifest. Unknown spend is a reason to block."""
    if row.get("source") != "previous":
        return [], None, None
    earlier = list(row.get("previous_run_ids") or [])
    if earlier and all((runs_root / run_id).is_dir() for run_id in earlier):
        return earlier, None, None
    recorded = row.get("previous_spend_usd")
    if isinstance(recorded, (int, float)) and not isinstance(recorded, bool):
        return [], float(recorded), None
    return [], None, "spend of the previous submission's row is unknown"


def build(
    rows: list[dict], runs_root: Path, ceiling: float, discover: bool, named: set[str]
) -> tuple[dict, list[dict]]:
    """Provenance for the selected rows, and a block entry for every row over the ceiling."""
    problems = {}
    blocked = []
    for row in rows:
        earlier, recorded, unknown = _carried(row, runs_root)
        recorded_ids = [] if earlier or recorded is None else list(row.get("previous_run_ids") or [])
        contributors = list(dict.fromkeys(earlier + list(row.get("contributing_run_ids") or [])))
        contributors = [run_id for run_id in contributors if run_id not in recorded_ids]
        others = unlisted_runs(row["name"], named | set(earlier) | set(recorded_ids), runs_root)
        spend_ids = contributors + (list(others) if discover else [])
        donors = {item.get("run") for item in row.get("merged_from") or [] if isinstance(item, dict)}
        calls, spend = _calls(spend_ids, runs_root, row.get("run_id"), donors)
        spend = round(spend + (recorded or 0.0), 6)
        entry = {
            "source": row["source"],
            "run_id": row.get("run_id"),
            "proof_id": row.get("proof_id"),
            "graph_id": row.get("graph_id"),
            "label": row.get("label"),
            "proof_sha256": None,
            "model": {
                "name": (row.get("config") or {}).get("model"),
                "provider": (row.get("config") or {}).get("provider"),
                "version": (row.get("config") or {}).get("model_version"),
            },
            "pinned_sources": row.get("source_versions") or [],
            "toolchains": [
                version for version, _commit in row.get("source_versions") or [] if isinstance(version, str)
            ],
            "local_verification": {
                "proxy": row.get("proxy"),
                "recorded_proxy": row.get("recorded_proxy"),
                "tokens": row.get("tokens"),
                "heartbeats": row.get("heartbeats"),
                "recorded_tokens": row.get("recorded_tokens"),
                "recorded_heartbeats": row.get("recorded_heartbeats"),
                "passed": row.get("passed") or {},
            },
            "tool_call_id": row.get("tool_call_id"),
            "request_id": row.get("request_id"),
            "turn": _turn(row),
            "spend_usd": spend,
            "ceiling_usd": ceiling,
            "calls": calls,
            "unlisted_runs": others,
            "run_ids": spend_ids + recorded_ids,
        }
        if recorded is not None:
            entry["carried_spend_usd"] = recorded
            entry["carried_run_ids"] = recorded_ids
        code = _code(row)
        if code is not None:
            entry["code"] = code
        directory = row.get("directory")
        if directory:
            path = Path(directory)
            entry["trace_ids"] = trace_ids(path, row.get("config") or {})
            entry["ledger_paths"] = {
                name: str(path / name)
                for name in ("ledger.jsonl", "cost-ledger.jsonl", "trace-journal.jsonl", "submission.json")
            }
        if unknown:
            blocked.append(
                {
                    "row": row["name"],
                    "candidate": row.get("graph_id"),
                    "proof_id": row.get("proof_id"),
                    "label": row.get("label"),
                    "reasons": [unknown],
                }
            )
        elif spend > ceiling + 1e-9:
            parts = [f"{call['run_id']} ${call['settled_usd']:.4f}" for call in calls]
            if recorded is not None:
                parts.append(f"previous submission ${recorded:.4f}")
            run_list = ", ".join(parts) or "none"
            blocked.append(
                {
                    "row": row["name"],
                    "candidate": row.get("graph_id"),
                    "proof_id": row.get("proof_id"),
                    "label": row.get("label"),
                    "reasons": [f"spend ${spend:.4f} across {run_list} exceeds the ${ceiling:.2f} per-problem ceiling"],
                }
            )
        problems[row["name"]] = entry
    return problems, blocked
