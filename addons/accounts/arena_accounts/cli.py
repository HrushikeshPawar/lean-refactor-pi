"""The `accounts` command line: quota status, lane files and resume of usage-limited runs."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml
from cyclopts import App

from arena import engine
from arena_accounts import codex_limits, quota

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "accounts.yaml"
CODEX_STOP_PCT = 95.0

app = App(name="accounts", help="Account quota, lane files and resume of usage-limited runs.", result_action="return_value")


def load_config(path: Path) -> dict:
    data = yaml.safe_load(path.read_text()) or {}
    for account in data.get("accounts") or []:
        if account.get("kind") not in ("codex", "opencode-go") or not account.get("name") or not account.get("agent_dir"):
            raise ValueError(f"{path}: each account needs name, kind (codex|opencode-go) and agent_dir")
    return data


def account_state(account: dict, config: dict, runs_root: Path, now: datetime) -> dict:
    """Use per window, whether the account is exhausted, and a short note. Reads no secret."""
    limits = account.get("limits") or {}
    if account["kind"] == "codex":
        found = codex_limits.read_limits(Path(account.get("codex_home") or codex_limits.CODEX_HOME).expanduser())
        if found is None:
            return {"usage": {}, "unit": "%", "exhausted": False, "note": "codex limits unavailable"}
        usage = {"five_hour": found.five_hour_pct, "weekly": found.weekly_pct}
        stop = {name: limits.get(name, CODEX_STOP_PCT) for name in usage}
        return {"usage": usage, "unit": "%", "exhausted": quota.exhausted(usage, stop), "note": found.source}
    usage = quota.account_usage(account, runs_root, config.get("run_accounts") or {}, config["accounts"], now)
    return {"usage": usage, "unit": "$", "exhausted": quota.exhausted(usage, limits), "note": "billed, peak applied"}


def _cell(state: dict, account: dict, window: str) -> str:
    value = state["usage"].get(window)
    if value is None:
        return "-"
    limit = (account.get("limits") or {}).get(window)
    text = f"{value:.0f}%" if state["unit"] == "%" else f"${value:.2f}"
    return text if limit is None or state["unit"] == "%" else f"{text}/{float(limit):g}"


@app.command
def status(config: Path = DEFAULT_CONFIG, runs_root: Path | None = None) -> int:
    """Each account's 5-hour, weekly and monthly use."""
    cfg, now = load_config(config), datetime.now(UTC)
    root = runs_root or engine.RUNS_ROOT
    for account in cfg.get("accounts") or []:
        state = account_state(account, cfg, root, now)
        cells = " | ".join(f"{w} {_cell(state, account, w)}" for w in quota.WINDOWS)
        print(f"{account['name']:<12} {account['kind']:<11} {cells} | {'EXHAUSTED' if state['exhausted'] else 'ok'} ({state['note']})")
    return 0


def open_accounts(cfg: dict, root: Path) -> list[dict]:
    now = datetime.now(UTC)
    return [a for a in cfg.get("accounts") or [] if not account_state(a, cfg, root, now)["exhausted"]]


def lanes_for(accounts: list[dict]) -> list[dict]:
    return [{"name": a["name"], "agent_dir": str(a["agent_dir"])} for a in accounts]


@app.command
def lanes(out: Path, config: Path = DEFAULT_CONFIG, runs_root: Path | None = None) -> int:
    """Write a lanes file `[{name, agent_dir}]` for accounts with headroom."""
    cfg = load_config(config)
    chosen = lanes_for(open_accounts(cfg, runs_root or engine.RUNS_ROOT))
    out.write_text(yaml.safe_dump(chosen, sort_keys=False))
    print(f"{len(chosen)} lane(s) -> {out}")
    return 0 if chosen else 1


def stopped_runs(runs_root: Path) -> list[str]:
    ids = []
    for run in quota.run_dirs(runs_root):
        try:
            result = json.loads((run / "result.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(result, dict) and result.get("stop_reason") == "usage_limit":
            ids.append(run.name)
    return ids


@app.command(name="resume-stopped")
def resume_stopped(config: Path = DEFAULT_CONFIG, runs_root: Path | None = None, lanes_file: Path = Path("lanes.yaml")) -> int:
    """List runs stopped by a usage limit and print the resume command for accounts with room."""
    cfg, root = load_config(config), runs_root or engine.RUNS_ROOT
    ids = stopped_runs(root)
    print(f"stopped by usage limit: {' '.join(ids) or 'none'}")
    room = open_accounts(cfg, root)
    if not ids or not room:
        print("no resume: " + ("no stopped runs" if not ids else "no account has room"))
        return 1
    print(f"accounts with room: {', '.join(a['name'] for a in room)} (write the file: accounts lanes --out {lanes_file})")
    print(f"arena campaign --resume {' '.join(ids)} --lanes {lanes_file}")
    return 0


def main() -> None:
    result = app(sys.argv[1:])
    sys.exit(result if isinstance(result, int) else 0)
