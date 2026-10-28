"""Spend sums over a run's cost-ledger settle rows and Pi's session files (what `arena submit` audits)."""

from __future__ import annotations

import json
from pathlib import Path

COMPACTION_SOURCES = ("compaction",)  # settle rows of Pi's summary requests


def jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def _entry_usd(usage: object) -> float:
    cost = (usage or {}).get("cost") if isinstance(usage, dict) else None
    total = cost.get("total") if isinstance(cost, dict) else None
    return float(total) if isinstance(total, (int, float)) else 0.0


def session_spend(directory: Path) -> dict | None:
    """Pi's own record of paid usage: every message, compaction, branch summary and usage entry.

    Pi session files hold requests the cost ledger may never see settle, notably the summaries
    Pi sends for compaction. None when the run has no session file."""
    files = sorted((directory / "session").glob("*.jsonl"))
    if not files:
        return None
    usd = compaction_usd = 0.0
    compactions = 0
    for file in files:
        for row in jsonl(file):
            kind = row.get("type")
            if kind == "message":
                message = row.get("message") or {}
                if message.get("role") in ("assistant", "toolResult"):
                    usd += _entry_usd(message.get("usage"))
            elif kind in ("compaction", "branch_summary", "usage"):
                amount = _entry_usd(row.get("usage"))
                usd += amount
                if kind == "compaction" and amount:
                    compaction_usd += amount
                    compactions += 1
    return {"usd": usd, "compaction_usd": compaction_usd, "compactions": compactions}


def counted_settles(cost_events: list[dict]) -> tuple[list[dict], bool]:
    """One row per request. Unknown usage is incomplete, not a zero charge."""
    seen: set[tuple[str, str]] = set()
    kept: list[dict] = []
    unknown = False
    for event in cost_events:
        if event.get("kind") != "settle":
            continue
        if event.get("usage_known") is False:
            unknown = True
            continue
        # A settle row's own id names the request it charges; request_id is stamped from the
        # extension's current request and can repeat across distinct charges, so it is not a key.
        if event.get("id"):
            key = (str(event["id"]), str(event.get("session_entry_id") or ""))
            if key in seen:
                continue
            seen.add(key)
        kept.append(event)
    return kept, unknown




def ledger_spend(cost_events: list[dict], session_usd: float | None = None) -> dict:
    """The run's spend: the sum of the cost ledger's settle rows, each one call's actual cost.

    Pi's own session total is a cross-check: the spend never falls below it, so a call the ledger lost
    cannot lower it, and `gap_usd` exposes the difference."""
    settled = compaction_settled = 0.0
    compaction_settles = 0
    for event in counted_settles(cost_events)[0]:
        settled += float(event.get("usd") or 0.0)
        if event.get("source") in COMPACTION_SOURCES:
            compaction_settled += float(event.get("usd") or 0.0)
            compaction_settles += 1
    gap = max(0.0, session_usd - settled) if session_usd is not None else 0.0
    gap = gap if gap > 1e-9 else 0.0
    return {
        "ledger_settled_usd": round(settled, 6),
        "compaction_settled_usd": round(compaction_settled, 6),
        "compaction_settles": compaction_settles,
        "session_usd": None if session_usd is None else round(session_usd, 6),
        "gap_usd": round(gap, 6),
        "spent_usd": max(settled, session_usd or 0.0),
    }

