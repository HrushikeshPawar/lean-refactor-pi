"""Cheap live proof that one Arena run is readable in Langfuse before a paid matrix.

One real request per selected model, plus a read of the initial node.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from arena import models as model_config
from arena.campaign import run_dir
from arena.cli.run import PROFILES
from arena.engine import ROOT
from arena.traces import read_journal
from arena_langfuse.join import list_observations, preflight_problems
from arena_langfuse.plugin import PATCH_SHA256, plugin_problems
from arena_langfuse.receipt import write_receipt

EXTENSION = Path(__file__).resolve().parents[1] / "extension"


def execute(theorem: str = "Core.InitsUpdatesComm", profiles_csv: str | None = None, json_output: bool = False) -> int:
    """One traced request through each profile's orchestrator model; the receipt is keyed by that model."""
    profiles = [item.strip() for item in (profiles_csv or ",".join(PROFILES)).split(",") if item.strip()]
    unknown = [profile for profile in profiles if profile not in PROFILES]
    if unknown or len(profiles) != len(set(profiles)):
        print(f"error: profiles must be distinct members of {', '.join(PROFILES)}", file=sys.stderr)
        return 2
    models = [model_config.profile_models(profile)[0] for profile in profiles]
    problems = plugin_problems()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1

    covered = {}
    failed = False
    for profile, model in zip(profiles, models, strict=True):
        run_id = f"preflight-{model.replace('.', '-')}-{uuid.uuid4().hex[:8]}"
        started = datetime.now(UTC)
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "arena.cli",
                "run",
                "--profile",
                profile,
                "--theorem",
                theorem,
                "--run-id",
                run_id,
                "--pi-extension",
                str(EXTENSION),
                "--limit-usd",
                "0.10",
                "--thinking",
                "off",
                "--preflight",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=300,
        )
        directory = run_dir(run_id)
        journal_path = directory / "trace-journal.jsonl"
        journal = read_journal(journal_path)
        observations, problems = _wait(run_id, started, journal)
        trace_ids = sorted({trace_id for row in observations if isinstance((trace_id := row.get("traceId")), str)})
        if not json_output:
            print(
                f"{model} session={run_id} exit={proc.returncode} observations={len(observations)} traces={','.join(trace_ids)}"
            )
        if proc.returncode != 0 or problems:
            failed = True
            print(proc.stderr[-1500:], file=sys.stderr)
            for item in problems:
                print(item, file=sys.stderr)
            continue
        # The journal is opened 0600, but a filesystem that ignores chmod (fuseblk) keeps its own
        # mode; record what the file really has rather than claim owner-only access.
        covered[model] = {
            "session_id": run_id,
            "trace_ids": trace_ids,
            "journal_mode": oct(journal_path.stat().st_mode & 0o777),
        }
    receipt = {
        "status": "pass" if covered and not failed and set(covered) == set(models) else "fail",
        "patch_sha256": PATCH_SHA256,
        "models": covered,
    }
    write_receipt(receipt)
    if json_output:
        print(json.dumps(receipt, ensure_ascii=False))
    if receipt["status"] != "pass":
        if not json_output:
            print("preflight failed", file=sys.stderr)
        return 1
    if not json_output:
        print(f"preflight passed for {', '.join(models)}")
    return 0


def _wait(run_id: str, started: datetime, journal: list[dict]) -> tuple[list[dict], list[str]]:
    deadline = time.monotonic() + 30
    observations: list[dict] = []
    problems = ["missing Langfuse observations"]
    while time.monotonic() < deadline:
        try:
            observations = list_observations(run_id, started)
        except RuntimeError as error:
            problems = [str(error)]
            time.sleep(2)
            continue
        problems = preflight_problems(journal, observations)
        if not problems:
            return observations, []
        if not any("missing" in item or "unjoinable" in item for item in problems):
            return observations, problems
        time.sleep(2)
    return observations, problems
