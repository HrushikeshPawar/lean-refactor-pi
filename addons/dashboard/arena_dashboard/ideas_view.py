"""The idea log and what hangs off it, for the viewer. Read-only: `ideas.jsonl`, `ledger.jsonl`, `cost-ledger.jsonl`.

`arena/ideas.py` writes one row per attempt (who tried which move on which node, and how it ended). Everything here is
a plain reshaping of rows the run already recorded: the log itself, the cards the harness showed (`card_shown`), the
refused tool calls (`rejected`), and spend per actor next to what each actor won.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

FIELDS = (
    "id", "ts", "actor", "job", "role", "node", "parent", "steps", "pstep", "move", "when", "kind", "removed", "added",
    "outcome", "tokens", "hb", "score", "verified", "status", "new_best", "harness", "shape_text", "sources", "call",
    "idea_ref", "closed",
)
CARD_WINDOW = 2.0  # seconds: cards shown in one batch share a moment


def _jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _labels(directory: Path) -> dict[str, str]:
    from arena.orchestration import worker_job_labels

    try:
        return worker_job_labels(directory)
    except (OSError, KeyError, ValueError):
        return {}


def _actor_names(rows: list[dict], labels: dict[str, str]) -> dict[str, dict]:
    """Actor id to {job, role}: the orchestrator is `sol`; a job's role is the one its attempts carry."""
    names: dict[str, dict] = {"sol": {"job": None, "role": "sol"}}
    for actor, job in labels.items():
        names[actor] = {"job": job, "role": None}
    for row in rows:
        if row.get("actor"):
            found = names.setdefault(row["actor"], {"job": row.get("job"), "role": None})
            found["job"] = found["job"] or row.get("job")
            found["role"] = found["role"] or row.get("role")
    return names


def _cards_for(row: dict, shown: list[dict]) -> list[dict]:
    """The newest batch of cards the harness showed this actor before the attempt."""
    mine = [c for c in shown if c["actor"] == row.get("actor") and c["ts"] <= (row.get("ts") or 0)]
    if not mine:
        return []
    last = mine[-1]["ts"]
    return [{"card": c["card"], "how": c["how"], "t": c["t"], "best": c["best"]} for c in mine if last - c["ts"] <= CARD_WINDOW]


def summary(rows: list[dict]) -> dict:
    roles: dict[str, dict] = {}
    for row in rows:
        found = roles.setdefault(row.get("role") or "?", {"attempts": 0, "wins": 0})
        found["attempts"] += 1
        found["wins"] += 1 if row.get("status") == "win" else 0
    for found in roles.values():
        found["win_rate"] = found["wins"] / found["attempts"] if found["attempts"] else 0
    return {
        "attempts": len(rows),
        "wins": sum(1 for r in rows if r.get("status") == "win"),
        "kept": sum(1 for r in rows if r.get("status") == "kept"),
        "failed": sum(1 for r in rows if r.get("status") == "failed"),
        "new_bests": sum(1 for r in rows if r.get("new_best")),
        "roles": roles,
    }


def spend_by_actor(cost_events: list[dict], rows: list[dict], names: dict[str, dict]) -> list[dict]:
    """Requests, cost, attempts, wins and new bests per actor; the orchestrator first, then jobs in order."""
    from arena.spend import counted_settles

    paid: dict[str, dict] = {}
    for event in counted_settles(cost_events)[0]:
        found = paid.setdefault(event.get("actor_id") or "?", {"requests": 0, "usd": Decimal(0)})
        found["requests"] += 1
        found["usd"] += Decimal(str(event.get("usd") or 0))
    total = sum((v["usd"] for v in paid.values()), Decimal(0))
    out = []
    for actor in set(paid) | {r["actor"] for r in rows if r.get("actor")}:
        mine = [r for r in rows if r.get("actor") == actor]
        usd = float(paid.get(actor, {"usd": Decimal(0)})["usd"])
        wins = sum(1 for r in mine if r.get("status") == "win")
        bests = sum(1 for r in mine if r.get("new_best"))
        info = names.get(actor, {})
        out.append({
            "actor": actor, "job": info.get("job"), "role": info.get("role"),
            "requests": paid.get(actor, {"requests": 0})["requests"], "usd": usd,
            "share": float(paid[actor]["usd"] / total) if actor in paid and total else 0,
            "attempts": len(mine), "wins": wins, "new_bests": bests,
            "usd_per_win": usd / wins if wins else None, "usd_per_best": usd / bests if bests else None,
        })
    out.sort(key=lambda r: (r["actor"] != "sol", int("".join(c for c in str(r["job"] or "") if c.isdigit()) or 99), r["actor"]))
    return out


def ideas_block(directory: Path, start: float | None, cost_events: list[dict] | None = None) -> dict:
    """The `ideas` key of graph.json and dashboard.json. Empty lists for a run with no idea log."""
    raw = _jsonl(directory / "ideas.jsonl")
    attempts = [r for r in raw if r.get("id") and "ts" in r]
    ledger = _jsonl(directory / "ledger.jsonl")
    labels = _labels(directory)
    names = _actor_names(attempts, labels)

    def seconds(ts):
        return round(ts - start, 1) if isinstance(ts, (int, float)) and start is not None else None

    def who(actor):
        info = names.get(actor, {})
        return {"job": info.get("job"), "role": info.get("role")}

    shown = [
        {"ts": r["ts"], "t": seconds(r["ts"]), "actor": r.get("actor"), **who(r.get("actor")), "card": r.get("card"),
         "how": r.get("how"), "best": r.get("best")}
        for r in ledger if r.get("kind") == "card_shown" and isinstance(r.get("ts"), (int, float))
    ]
    rejected = [
        {"t": seconds(r.get("ts")), "actor": r.get("actor"), **who(r.get("actor")), "tool": r.get("tool"), "code": r.get("code"),
         "reason": r.get("reason"), "turn": r.get("turn")}
        for r in ledger if r.get("kind") == "rejected"
    ]
    rows = []
    for row in attempts:
        item = {key: row.get(key) for key in FIELDS}
        item["t"] = seconds(row["ts"])
        item["cards"] = _cards_for(row, shown)
        item["goals"] = row.get("goals") or {}
        rows.append(item)
    uses: dict[str, int] = {}
    for card in shown:
        uses[card["card"]] = uses.get(card["card"], 0) + 1
    return {
        "rows": rows,
        "summary": summary(rows),
        "cards_shown": [{k: v for k, v in c.items() if k != "ts"} for c in shown],
        "card_uses": uses,
        "rejected": rejected,
        "spend_by_actor": spend_by_actor(cost_events or [], rows, names),
    }


def read_cost_events(directory: Path) -> list[dict]:
    return _jsonl(directory / "cost-ledger.jsonl")
