"""Billed spend of one account over its 5-hour, weekly and monthly windows, from run cost ledgers.

A call's list cost is the price-table cost Pi recorded (`usage_evidence`), falling back to the settle row's `usd`.
Billed cost is list cost times the model's peak multiplier at the settle time (`models.yaml` `peak`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from arena import models, spend

WINDOWS = {"five_hour": timedelta(hours=5), "weekly": timedelta(days=7), "monthly": timedelta(days=30)}


@dataclass(frozen=True)
class Call:
    when: datetime
    model: str
    list_usd: float | None  # Pi's price-table cost; None when the call left no usage evidence
    settled_usd: float  # what the run settled, already scaled by the peak multiplier at settlement


def read_run_config(run_dir: Path) -> dict:
    try:
        data = json.loads((run_dir / "run-config.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def counted_models(config: dict | None = None) -> tuple[str, ...]:
    """Models billed against an OpenCode Go style quota: the ones with a peak block."""
    config = config or models.load()
    return tuple(name for name, model in config["models"].items() if "peak" in model)


def run_calls(run_dir: Path, only: tuple[str, ...] | None = None) -> list[Call]:
    """One Call per settled request of the run whose model is in `only` (default: models with a peak block)."""
    config = read_run_config(run_dir)
    wanted = only if only is not None else counted_models()
    rows = spend.jsonl(run_dir / "cost-ledger.jsonl")
    listed = {
        str(row["id"]): float(row["usage"]["cost"]["total"])
        for row in rows
        if row.get("kind") == "usage_evidence" and row.get("id") and (row.get("usage") or {}).get("cost", {}).get("total") is not None
    }
    calls = []
    for row in spend.counted_settles(rows)[0]:
        model = config.get("model") if row.get("actor_id") == "sol" else config.get("worker_model")
        if model not in wanted:
            continue
        settled = float(row.get("usd") or 0.0)
        calls.append(
            Call(datetime.fromtimestamp(row["ts"] / 1000, UTC), model, listed.get(str(row.get("id"))), settled)
        )
    return calls


def billed(call: Call, config: dict | None = None) -> float:
    if call.list_usd is None:
        return call.settled_usd
    return call.list_usd * models.peak_multiplier(call.model, call.when, config)


def window_usage(calls: list[Call], now: datetime, config: dict | None = None) -> dict[str, float]:
    """Billed USD inside each rolling window ending at `now`."""
    return {
        name: sum(billed(call, config) for call in calls if now - span <= call.when <= now) for name, span in WINDOWS.items()
    }


def run_account(run_dir: Path, run_accounts: dict[str, str], accounts: list[dict]) -> str | None:
    """The account a run used: its run-config `agent_dir`, else the explicit run -> account mapping."""
    source = read_run_config(run_dir).get("agent_dir")
    if source:
        here = Path(str(source)).expanduser().resolve()
        for account in accounts:
            if Path(str(account["agent_dir"])).expanduser().resolve() == here:
                return account["name"]
    return run_accounts.get(run_dir.name)


def run_dirs(runs_root: Path) -> list[Path]:
    return sorted({ledger.parent for pattern in ("*/cost-ledger.jsonl", "*/*/cost-ledger.jsonl") for ledger in runs_root.glob(pattern)})


def account_usage(
    account: dict, runs_root: Path, run_accounts: dict[str, str], accounts: list[dict], now: datetime, config: dict | None = None
) -> dict[str, float]:
    only = tuple(account["models"]) if account.get("models") else None
    calls = [
        call
        for run in run_dirs(runs_root)
        if run_account(run, run_accounts, accounts) == account["name"]
        for call in run_calls(run, only)
    ]
    return window_usage(calls, now, config)


def exhausted(usage: dict[str, float], limits: dict) -> bool:
    return any(name in limits and usage[name] >= float(limits[name]) for name in WINDOWS)
