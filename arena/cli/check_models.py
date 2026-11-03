"""Live smoke check: a one-turn `arena run --preflight` per profile model proves Pi starts with the arena extension and\nthe model answers; the harness cost ledger is then compared with what OpenRouter billed for the same responses."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from arena import models
from arena.engine import ROOT

BILLING_URL = "https://openrouter.ai/api/v1/generation?id="
RELATIVE_TOLERANCE = 0.10
ABSOLUTE_TOLERANCE_USD = 0.0002
FETCH_RETRY_S = 20
PROFILES = models.profile_names()


@dataclass(frozen=True, kw_only=True)
class CheckModelsOptions:
    """Options for the live model smoke check."""

    profile: Literal[PROFILES] = "openrouter"  # models.yaml `profiles`: which two models to ask
    agent_dir: Path = Path(".pi-agent")  # the source Pi agent dir `arena run` seeds from


class BillingError(Exception):
    """The billed cost could not be read; the message says why."""


def pi_version() -> str:
    done = subprocess.run(["pi", "--version"], capture_output=True, text=True, timeout=30)
    return (done.stdout + done.stderr).strip().splitlines()[-1]


def http_get(url: str, key: str) -> tuple[int, dict]:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, {}


THEOREM = "Core.InitsUpdatesComm"  # any benchmark row: a preflight sends no packet, only the one-turn instruction


def profile_for(model: str, config: dict) -> str | None:
    """The first profile whose orchestrator is `model`: a preflight run asks the orchestrator only."""
    return next((name for name, row in config["profiles"].items() if row["orchestrator"] == model), None)


def preflight(profile: str, agent_dir: Path, runs_root: Path, timeout: int = 600) -> tuple[int, str]:
    """One `arena run --preflight`: the real Pi launch, extension and cost ledger, one model turn, no Lean."""
    argv = [
        sys.executable, "-c", "from arena.cli import main; raise SystemExit(main())",
        "run", "--profile", profile, "--theorem", THEOREM, "--run-id", f"check-{profile}", "--limit-usd", "0.2",
        "--agent-dir", str(agent_dir.resolve()), "--no-lean-session", "--plain", "--preflight",
    ]  # fmt: skip
    env = {**os.environ, "ARENA_RUNS_ROOT": str(runs_root)}
    done = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    return done.returncode, done.stdout + done.stderr


def ledger_calls(run_dir: Path) -> dict[str, dict]:
    """Usage the harness charged, by provider response id."""
    calls = {}
    path = run_dir / "cost-ledger.jsonl"
    for line in path.read_text().splitlines() if path.is_file() else []:
        row = json.loads(line) if line.strip() else {}
        if row.get("kind") == "usage_evidence" and row.get("response_id") and row.get("usage_known"):
            calls[row["response_id"]] = row["usage"]
    return calls


def billed_cost(generation_id: str, key: str, retry_s: float = FETCH_RETRY_S) -> float:
    """OpenRouter's billed cost for one generation; the record can lag a few seconds."""
    deadline = time.monotonic() + retry_s
    while True:
        status, body = http_get(BILLING_URL + generation_id, key)
        if status in (401, 402):
            raise BillingError(
                f"OpenRouter returned HTTP {status} ({'invalid key' if status == 401 else 'no credits'})"
            )
        if status == 200 and isinstance(body.get("data"), dict) and body["data"].get("total_cost") is not None:
            return float(body["data"]["total_cost"])
        if time.monotonic() >= deadline:
            raise BillingError(f"no billing record for {generation_id} after {retry_s:g} s (last HTTP {status})")
        time.sleep(2)


def _tokens(calls: dict[str, dict]) -> str:
    total = lambda key: sum(usage.get(key, 0) for usage in calls.values())  # noqa: E731
    return f"{total('input')}/{total('output')}/{total('cacheRead')}"


def check_model(model: str, options: CheckModelsOptions, config: dict, key: str | None) -> tuple[list[str], str | None]:
    """(table cells, failure reason or None) for one model."""
    profile = profile_for(model, config)
    if profile is None:
        return [model, "no", "-", "-", "-", "-", "-"], f"{model}: no profile in models.yaml has it as orchestrator"
    with tempfile.TemporaryDirectory(prefix="arena-check-models-") as scratch:
        code, output = preflight(profile, options.agent_dir, Path(scratch))
        calls = ledger_calls(Path(scratch) / "pi-budget" / f"check-{profile}")
    if code != 0 or not calls:
        lines = output.strip().splitlines() or ["no output"]
        detail = next((line.split("; ", 4)[-1] for line in lines if "provider response" in line and "error" in line), lines[-1])[:300]
        return [model, "no", "-", "-", "-", "-", "-"], f"{model}: preflight exit {code}, {len(calls)} charged calls: {detail}"
    ours = sum(float((usage.get("cost") or {}).get("total", 0.0)) for usage in calls.values())
    cells = [model, "yes", str(len(calls)), _tokens(calls), f"${ours:.6f}"]
    if key is None:
        return [*cells, "skipped", "-"], None
    try:
        billed = sum(billed_cost(response_id, key) for response_id in calls)
    except BillingError as error:
        return [*cells, "-", "-"], f"{model}: {error}"
    diff = ours - billed
    failure = None
    if abs(diff) > max(RELATIVE_TOLERANCE * billed, ABSOLUTE_TOLERANCE_USD):
        failure = f"{model}: harness cost ${ours:.6f} differs from billed ${billed:.6f} by more than max(10%, $0.0002)"
    return [*cells, f"${billed:.6f}", f"{diff:+.6f}"], failure


def execute(options: CheckModelsOptions, exported: list[str]) -> int:
    config = models.load()
    version = pi_version()
    names = models.profile_models(options.profile, config)
    uses_openrouter = any(models.provider(name, config) == "openrouter-pin" for name in names)
    key_env = config["providers"]["openrouter-pin"]["api_key_env"]
    key = os.environ.get(key_env) if uses_openrouter else None
    source = ".env" if key_env in exported else "environment"
    print(f"pi {version}; {key_env} from {source}" if key else f"pi {version}; {key_env} is not set")
    if uses_openrouter and not key:
        print(f"FAIL: set {key_env} in .env", flush=True)
        return 1
    if not uses_openrouter:
        print("profile does not use OpenRouter: billed-cost check skipped")
    header = ["model", "answered", "calls", "tokens in/out/cache", "harness cost", "OpenRouter cost", "diff"]
    rows, failures = [header], []
    for name in dict.fromkeys(names):
        cells, failure = check_model(name, options, config, key)
        rows.append(cells)
        if failure:
            failures.append(failure)
    widths = [max(len(row[i]) for row in rows) for i in range(len(header))]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths, strict=True)).rstrip())
    for failure in failures:
        print(f"FAIL: {failure}")
    print("PASS" if not failures else "FAILED")
    return 1 if failures else 0
