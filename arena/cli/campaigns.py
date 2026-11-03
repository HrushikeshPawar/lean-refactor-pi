#!/usr/bin/env python3
"""Run a paid comparison campaign: theorem rows x models x N replicates, `--jobs` at a time.

Each row gets one certified kickoff packet shared by all its runs. Nothing is spent unless every row's
packet certifies with its mandatory sections. `--dry-run` prints the plan and worst-case cost.

    python arena campaign --prefix v6c1 --rows Core.InitsUpdatesComm,fundamental_theorem_of_variational_calculus' \\
        --profile openrouter --limit-usd 0.10 --replicates 1

`--profile` (models.yaml `profiles`) names the orchestrator and worker model every run uses.

`--thinking`, `--cards`, `--code-mode` and `--pi-extension` are the run options every run gets (declared once, in `arena.cli.run.RunSettings`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import asdict, dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Any, Literal

from cyclopts import Parameter
from rich.console import Console
from rich.table import Table

from arena import engine, lean_session, resume_repair, scheduler
from arena import models as model_config
from arena.cli import live
from arena.cli.run import CONFIG, PROFILES, RunSettings
from arena.engine import ROOT, RUNS_ROOT
from arena.run_dir import RunSchemaError, open_run

RUNS = RUNS_ROOT / "pi-budget"
HELPER_DECL = re.compile(r"(?m)^\s*(?:private\s+|protected\s+)?(?:theorem|lemma)\s+\S+")


MIN_FREE_GB = 8.0  # MemAvailable needed before another run starts (nothing else in flight)
CLEANUP_WAIT_S = 300.0  # longest wait for finished runs' Lean processes to go and memory to come back
EVALUATIONS = RUNS_ROOT / "evaluations"
LEAN_UNHEALTHY_EXIT = 75  # keep equal to arena.lean_health.EXIT_CODE


class CampaignAbort(Exception):
    """A pre-spend gate failed; nothing was run."""


class NotLaunched(Exception):
    """The operator stopped the campaign before this run was launched."""


def stamped(message: str) -> str:
    return f"{time.strftime('%H:%M:%S')} {message}"


class CampaignLog:
    """Append-only plain log of every progress line, flushed after each line so `tail -f` works."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._file = path.open("a", encoding="utf-8")

    def line(self, text: str) -> None:
        self._file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
        self._file.flush()

    def close(self) -> None:
        self._file.close()


class Progress:
    """Where campaign progress goes: the live view when one is up, else the plain lines (pipes, tests and
    `--plain`). Each plain line is also appended to the campaign log. Each method falls back to its plain line
    when the view is off or has just failed."""

    def __init__(self, board: live.CampaignDisplay | None = None, log: CampaignLog | None = None):
        self.board = board
        self.log = log
        self._pending: list[str] = []
        self._owns_log = False

    def record(self, text: str) -> None:
        if self.log is None:
            self._pending.append(text)
        else:
            self.log.line(text)

    def attach(self, log: CampaignLog) -> None:
        """Open the campaign log once the campaign directory is allowed to exist, and flush lines held until then."""
        self.log = log
        self._owns_log = True
        pending, self._pending = self._pending, []
        for text in pending:
            log.line(text)

    def event(self, message: str) -> None:
        """A timestamped event line (start, cleanup, done)."""
        line = stamped(message)
        self.record(line)
        if not (self.board and self.board.log(message)):
            print(line, flush=True)

    def note(self, message: str) -> None:
        self.record(message)
        if not (self.board and self.board.log(message, stamp=False)):
            print(message, flush=True)

    def step_begin(self, key: str, label: str, detail: str, plain: str | None, **match) -> None:
        if plain is not None:
            self.record(plain)
        if not (self.board and self.board.step_begin(key, label, detail, **match)) and plain is not None:
            print(plain, flush=True)

    def step_end(self, key: str, ok: bool, detail: str, plain: str | None) -> None:
        if plain is not None:
            self.record(plain)
        if not (self.board and self.board.step_end(key, ok, detail)) and plain is not None:
            print(plain, flush=True)

    @property
    def showing(self) -> bool:
        return self.board is not None and self.board.active

    def plain(self, message: str) -> None:
        """A line only the plain output has (the live view shows the same thing as a step or on the board)."""
        self.record(message)
        if not self.showing:
            print(message, flush=True)

    def close(self) -> None:
        """Stop the live view (last frame drawn, cursor back); later output is plain."""
        board, self.board = self.board, None
        if board is not None:
            board.stop()


class StopControl:
    """Operator stop while runs are in flight (Ctrl+C, SIGTERM or SIGHUP). The first launches nothing more and sends
    each running `arena run` one SIGINT, which it treats as a clean stop: Pi is asked to stop, cost.json and
    result.json are written. The second sends another, on which each run kills its Pi's process group at once and
    still writes its result. Any further one kills each run's own process group (its exact PGID: runs are started
    in their own session, so the terminal's Ctrl+C reaches only the campaign)."""

    SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)

    def __init__(self, progress: Progress | None = None, kill_fn=os.killpg):
        self.progress = progress or Progress()
        self.kill_fn = kill_fn
        self.requests = 0
        self.event = threading.Event()
        self.children: dict[int, subprocess.Popen] = {}
        self.lock = threading.Lock()
        self.previous: dict[int, object] = {}

    @property
    def requested(self) -> bool:
        return self.event.is_set()

    def install(self) -> None:
        for number in self.SIGNALS:
            with suppress(ValueError):  # not the main thread: nothing to install
                self.previous[number] = signal.signal(number, self.handle)

    def restore(self) -> None:
        for number, handler in self.previous.items():
            with suppress(ValueError, TypeError):
                signal.signal(number, handler)  # ty: ignore[invalid-argument-type]
        self.previous.clear()

    def track(self, process: subprocess.Popen) -> None:
        with self.lock:
            self.children[process.pid] = process
        if self.requested:  # the stop came while it was being launched
            with suppress(OSError):
                process.send_signal(signal.SIGINT)

    def untrack(self, process: subprocess.Popen) -> None:
        with self.lock:
            self.children.pop(process.pid, None)

    def running(self) -> list[subprocess.Popen]:
        with self.lock:
            children = list(self.children.values())
        return [process for process in children if process.poll() is None]

    def handle(self, _signum=None, _frame=None) -> None:
        self.requests += 1
        self.event.set()
        running = self.running()
        if self.requests == 1:
            message = (
                f"stop requested: no new runs; asking {len(running)} running run(s) to stop cleanly and write their "
                "summaries (Ctrl+C again to force)"
            )
        elif self.requests == 2:
            message = f"forcing: {len(running)} run(s) kill their Pi now (Ctrl+C again kills the runs themselves)"
        else:
            message = f"killing {len(running)} run(s) by process group"
        self.progress.event(message)
        for process in running:
            with suppress(OSError):
                if self.requests <= 2:
                    process.send_signal(signal.SIGINT)
                elif process.poll() is None:
                    self.kill_fn(process.pid, signal.SIGKILL)


def run_child(command: list[str], stop: StopControl | None = None, **kwargs) -> subprocess.CompletedProcess:
    """`subprocess.run` for one `arena run`, in its own session so only the campaign sees the terminal's Ctrl+C and
    decides what each run gets (see StopControl)."""
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, start_new_session=True, **kwargs) as process:
        if stop is not None:
            stop.track(process)
        try:
            code = process.wait()
        finally:
            if stop is not None:
                stop.untrack(process)
    return subprocess.CompletedProcess(command, code)


def slug(text: str, limit: int = 40) -> str:
    """A path-safe run-ID part; a cut name ends in a short hash so two long names that share a prefix stay distinct."""
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", text)
    if len(safe) <= limit:
        return safe.strip("-._") or "row"
    return safe[: limit - 9].strip("-._") + "-" + hashlib.sha1(text.encode()).hexdigest()[:8]


def read_lanes_single(agent_dir: Path) -> list[dict]:
    """`--agent-dir` alone: one lane."""
    if not Path(agent_dir).is_dir():
        raise ValueError(f"--agent-dir {agent_dir} is not a directory")
    return [{"name": "default", "agent_dir": str(agent_dir)}]


def read_lanes(path: Path) -> list[dict]:
    """A lanes file: a YAML list of `{name, agent_dir}`. Strict: both keys, distinct names, existing directories."""
    from arena import models as yaml_subset

    items: list[dict] = []
    for raw in Path(path).read_text().splitlines():
        line = yaml_subset._strip_comment(raw).strip()
        if not line:
            continue
        if line.startswith("- "):
            line = line[2:].strip()
            items.append({})
            if line.startswith("{"):
                items[-1].update(yaml_subset._value(line))
                continue
        key, colon, rest = line.partition(":")
        if not items or not colon or not rest.strip():
            raise ValueError(f"{path}: cannot read line {raw.strip()!r}")
        items[-1][key.strip()] = yaml_subset._value(rest)
    lanes = []
    for item in items:
        if set(item) != {"name", "agent_dir"}:
            raise ValueError(f"{path}: each lane needs exactly name and agent_dir, got {sorted(item)}")
        if not isinstance(item["name"], str) or not isinstance(item["agent_dir"], str) or not item["name"]:
            raise ValueError(f"{path}: lane name and agent_dir must be non-empty text, got {item!r}")
        lanes.append({"name": item["name"], "agent_dir": str(Path(item["agent_dir"]).expanduser())})
    if not lanes:
        raise ValueError(f"{path}: no lanes")
    if len({lane["name"] for lane in lanes}) != len(lanes):
        raise ValueError(f"{path}: lane names must be distinct")
    for lane in lanes:
        if not Path(lane["agent_dir"]).is_dir():
            raise ValueError(f"{path}: lane {lane['name']!r}: agent_dir {lane['agent_dir']} is not a directory")
    return lanes


def assign_lanes(specs: list[dict], lanes: list[dict]) -> list[dict]:
    """Rows go to lanes in turn (all replicates of a row stay on its lane); specs keep their planned order."""
    lane_of = {row: lanes[number % len(lanes)] for number, row in enumerate(dict.fromkeys(s["row"] for s in specs))}
    return [{**spec, "lane": lane_of[spec["row"]]["name"], "agent_dir": lane_of[spec["row"]]["agent_dir"]} for spec in specs]


def resume_specs(
    run_ids: list[str], lanes: list[dict], limit_usd: float | None = None, profile: str | None = None
) -> list[dict]:
    """One resume spec per run, from its own run-config.json (same schema only), spread over the lanes in turn;
    `limit_usd`, when given, continues each run under that higher limit, and `profile` under those models."""
    specs = []
    for number, run_id in enumerate(run_ids):
        config = open_run(RUNS / run_id)
        lane = lanes[number % len(lanes)]
        chosen = profile or config.profile
        specs.append(
            {
                "row": config.theorem,
                "profile": chosen,
                "model": model_config.profile_models(chosen, CONFIG)[0],
                "replicate": 0,
                "run_id": run_id,
                "resume": True,
                "limit_usd": resume_repair.effective_limit(config.limit_usd, limit_usd),
                "thinking": config.thinking,
                # A resumed run continues its own session, so it keeps the packet it started with.
                "packet_sha256": config.packet_sha256,
                "lane": lane["name"],
                "agent_dir": lane["agent_dir"],
            }
        )
    return specs


def discover_runs(prefix: str, rows: list[str]) -> tuple[list[str], list[str], list[str]]:
    """What `--resume` without run ids does for a campaign prefix: (stopped run ids to resume, rows that have no run
    yet, rows already done). A row is done when one of its runs ended at the spend cap or has spent its limit; a
    row whose runs all stopped early resumes the one that spent most. Runs are `<prefix>-*` directories and the
    run ids the prefix's campaign.json lists."""
    from arena import run_control
    from arena.result import read_result

    names = {path.name for path in RUNS.glob(f"{prefix}-*") if path.name != f"{prefix}-campaign"}
    with suppress(OSError, ValueError, KeyError):
        names |= set(json.loads((RUNS / f"{prefix}-campaign" / "campaign.json").read_text())["settings"]["order"])
    by_row: dict[str, list[tuple[float, str]]] = {}
    done: set[str] = set()
    for name in sorted(names):
        directory = RUNS / name
        try:
            config = open_run(directory)
        except (RunSchemaError, OSError):
            continue
        view = run_control.observed_spend(directory) or {}
        spent = float(view.get("total") or 0)
        reason = (read_result(directory) or {}).get("stop_reason") or view.get("stop_reason")
        if reason == "spend_threshold" or (config.limit_usd is not None and spent >= config.limit_usd):
            done.add(config.theorem)
        else:
            by_row.setdefault(config.theorem, []).append((spent, name))
    resume = [max(by_row[row])[1] for row in rows if row in by_row and row not in done]
    fresh = [row for row in rows if row not in by_row and row not in done]
    return resume, fresh, [row for row in rows if row in done]


def plan(prefix: str, rows: list[str], profile: str, replicates: int, group_of=None) -> list[dict]:
    """Plan row-major specs, optionally grouping rows by a stable cache key. Run IDs and reports name the profile's
    orchestrator model."""
    if replicates < 1:
        raise ValueError("--replicates must be at least 1")
    if not rows or len(set(rows)) != len(rows):
        raise ValueError("rows must be non-empty and distinct")
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}; choose from {', '.join(PROFILES)}")
    model = model_config.profile_models(profile, CONFIG)[0]
    ordered_rows = rows if group_of is None else scheduler.plan_order(rows, group_of)
    specs = [
        {
            "row": row,
            "profile": profile,
            "model": model,
            "replicate": k,
            "run_id": f"{prefix}-{slug(row)}-{slug(model)}-r{k}",
        }
        for row in ordered_rows
        for k in range(1, replicates + 1)
    ]
    if len({spec["run_id"] for spec in specs}) != len(specs):
        raise ValueError("run IDs collide; use shorter distinct row names or another prefix")
    return specs


def worst_case_usd(specs: list[dict], limit: float) -> float:
    """The planned spend: every run's limit. A run's last call may overshoot its limit."""
    return round(sum(spec.get("limit_usd", limit) for spec in specs), 6)


def command(spec: dict, limit: float, thinking: str, run_flags: list[str]) -> list[str]:
    return [
        sys.executable,
        "-m",
        "arena.cli",
        "run",
        *(["--resume-run"] if spec.get("resume") else []),
        "--profile",
        spec["profile"],
        "--theorem",
        spec["row"],
        "--run-id",
        spec["run_id"],
        "--limit-usd",
        f"{limit:g}",
        "--thinking",
        spec.get("thinking") or thinking,
        *run_flags,
        *(["--agent-dir", spec["agent_dir"]] if "agent_dir" in spec else []),  # a campaign always sets it
    ]


def check_packets(
    rows: list[str], packet_fn=None, progress: Progress | None = None, team: tuple[str, str] | None = None
) -> dict[str, str]:
    """Row -> sha256 of its certified packet; with `team` (orchestrator, worker), also "row|orchestrator" -> sha256 of
    the packet that team gets. Any uncertifiable row aborts the campaign."""
    if packet_fn is None:
        from arena.campaign import packet as packet_fn
    progress = progress or Progress()
    hashes, failures = {}, []
    for index, row in enumerate(rows, 1):
        name, key = f"packet {index}/{len(rows)} {row}", f"packet:{row}"
        progress.step_begin(
            key,
            name,
            "building (Lean context; cached rows are quick, new rows take minutes)",
            f"{name}: building (Lean context; cached rows are quick, new rows take minutes)",
            status="building",
            row=row,
        )
        started = time.monotonic()
        try:
            text = packet_fn(row)
            by_model = {team[0]: packet_fn(row, *team)} if team else {}
        except Exception as error:
            failures.append(f"{row}: {error}")
            progress.step_end(key, False, str(error), f"{name}: FAILED after {time.monotonic() - started:.0f}s")
            continue
        hashes[row] = hashlib.sha256(text.encode()).hexdigest()
        hashes.update({f"{row}|{model}": hashlib.sha256(t.encode()).hexdigest() for model, t in by_model.items()})
        progress.step_end(
            key,
            True,
            f"certified ({len(text):,} chars)",
            f"{name}: certified in {time.monotonic() - started:.0f}s ({len(text):,} chars)",
        )
    if failures:
        raise CampaignAbort("packet certification failed: " + "; ".join(failures))
    return hashes


def check_indexes(rows: list[str], path_fn=None) -> None:
    """Every row needs its measure-version declaration index; search reads nothing else."""
    if path_fn is None:
        from arena.index import index_path as path_fn
    missing = [row for row in rows if path_fn(row) is None]
    if missing:
        raise CampaignAbort(
            f"declaration index missing for {', '.join(missing)}; build it with: "
            + "; ".join(f"uv run arena index build {row}" for row in missing)
        )


def helper_discovery(directory: Path, best_candidate: str | None) -> dict:
    """Model candidates that declare extra theorems/lemmas besides the target (helper discovery)."""
    ledger = []
    with suppress(OSError, ValueError):
        ledger = [json.loads(line) for line in (directory / "ledger.jsonl").read_text().splitlines() if line]
    ids = [event["proof_id"] for event in ledger if event.get("kind") == "candidate"]
    with_helpers, best_has = set(), False
    for _index, event in enumerate(e for e in ledger if e.get("kind") == "candidate"):
        if event.get("origin") != "model":
            continue
        try:
            text = (directory / "proofs" / f"{event['proof_id']}.lean").read_text()
        except OSError:
            continue
        if len(HELPER_DECL.findall(text)) > 1:  # the target theorem is the first declaration
            with_helpers.add(event["proof_id"])
            best_has = best_has or best_candidate == f"#{ids.index(event['proof_id']) + 1}"
    return {"candidates_with_helpers": len(with_helpers), "best_uses_helper": best_has}


def run_row(
    spec: dict,
    result: dict | None,
    exit_code: int,
    packet_sha256: str | None,
    expected_packet: str,
    directory: Path | None = None,
) -> dict:
    """One table row from the run's `result.json` (None when the run left none)."""
    result = result or {}
    best = result.get("best")
    return {
        **spec,
        "exit_code": exit_code,
        "packet_matches": packet_sha256 == expected_packet,
        "stop_reason": result.get("stop_reason"),
        "best_candidate": best.get("candidate") if best else None,
        "best_proxy": best.get("score") if best else None,
        "helpers": helper_discovery(directory, best.get("candidate") if best else None) if directory else None,
        **_spend(result, directory),
    }


def _spend(result: dict, directory: Path | None) -> dict:
    """Spend from the run's own authority (control.jsonl), which a stopped or crashed run still has;
    result.json is written only by a run that ends normally."""
    from arena import run_control

    view = run_control.observed_spend(directory) if directory else None
    if view is None:
        return {"spent_usd": result.get("spent_usd"), "unknown_cost_requests": 0}
    return {
        "spent_usd": float(view["total"]),
        "unknown_cost_requests": len(view.get("unknown_requests") or []),
        "stop_reason": result.get("stop_reason") or view.get("stop_reason"),
    }


def _stats(values: list[float | int | None]) -> dict | None:
    numeric: list[float] = []
    # The explicit narrowing loop keeps `None` out of the numeric collection for ty.
    for value in values:
        if value is not None:
            numeric.append(float(value))  # noqa: PERF401
    if not numeric:
        return None
    return {"min": min(numeric), "median": statistics.median(numeric), "max": max(numeric)}


def aggregate(runs: list[dict], expected: dict[str, str]) -> dict:
    """Group run rows by (row, model); distributions are over replicates."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for run in runs:
        groups.setdefault((run["row"], run["model"]), []).append(run)
    table = []
    for (row, model), items in groups.items():
        n = len(items)
        table.append(
            {
                "row": row,
                "model": model,
                "replicates": n,
                "verified_runs": sum(item["best_proxy"] is not None for item in items),
                "best_proxy": _stats([item["best_proxy"] for item in items]),
                "helper_runs": sum(bool((item["helpers"] or {}).get("candidates_with_helpers")) for item in items),
                "best_uses_helper_runs": sum(bool((item["helpers"] or {}).get("best_uses_helper")) for item in items),
                "spent_usd": {
                    **(_stats([item["spent_usd"] or 0 for item in items]) or {}),
                    "total": round(sum(item["spent_usd"] or 0 for item in items), 6),
                },
                "stop_reasons": {
                    reason: sum(item["stop_reason"] == reason for item in items)
                    for reason in sorted({str(item["stop_reason"]) for item in items})
                },
                "packet_matches": all(item["packet_matches"] for item in items),
            }
        )
    return {
        "identical_packets": all(item["packet_matches"] for item in runs),
        "expected_packets": expected,
        "groups": table,
        "runs": runs,
        "total_cost_usd": round(sum(item["spent_usd"] or 0 for item in runs), 6),
    }


def render(report: dict) -> str:
    def span(stats: dict | None, fmt: str = "{:g}") -> str:
        return "none" if not stats else "/".join(fmt.format(stats[key]) for key in ("min", "median", "max"))

    lines = [
        f"campaign: {len(report['runs'])} runs, spent ${report['total_cost_usd']:.4f}; "
        f"identical packets: {report['identical_packets']}"
    ]
    for g in report["groups"]:
        lines += [
            f"{g['row']} | {g['model']} | n={g['replicates']} (verified {g['verified_runs']})",
            f"  best-verified proxy min/median/max: {span(g['best_proxy'])}",
            f"  helper discovery: {g['helper_runs']} runs declared helpers, {g['best_uses_helper_runs']} in the best candidate",
            f"  spend per problem min/median/max: {span(g['spent_usd'], '${:.4f}')} (total ${g['spent_usd']['total']:.4f})",
            f"  stop reasons: {g['stop_reasons']}",
        ]
    skipped = lean_unhealthy_rows(report["runs"])
    if skipped:
        lines.append(
            f"LEAN UNHEALTHY: {len(skipped)} run(s) stopped lean_unhealthy (skipped or cut short): "
            + ", ".join(f"{run['run_id']} (${run['spent_usd'] or 0:.4f})" for run in skipped)
        )
    unreachable = provider_unreachable_rows(report["runs"])
    if unreachable:
        lines.append(
            f"PROVIDER UNREACHABLE (rerun): {len(unreachable)} run(s): "
            + ", ".join(f"{run['run_id']} (${run['spent_usd'] or 0:.4f})" for run in unreachable)
        )
    return "\n".join(lines) + "\n"


def requeue_specs(specs: list[dict], results: list[dict | None]) -> list[dict]:
    """One retry spec for each run that stopped Lean-unhealthy without spending on the model."""
    return [
        {**spec, "run_id": f"{spec['run_id']}-retry"}
        for spec, row in zip(specs, results, strict=True)
        if row is not None
        and not row.get("spent_usd")
        and (row.get("exit_code") == LEAN_UNHEALTHY_EXIT or row.get("stop_reason") == "lean_unhealthy")
    ]


def lean_unhealthy_rows(runs: list[dict]) -> list[dict]:
    return [
        run for run in runs if run.get("stop_reason") == "lean_unhealthy" or run.get("exit_code") == LEAN_UNHEALTHY_EXIT
    ]


def provider_unreachable_rows(runs: list[dict]) -> list[dict]:
    return [run for run in runs if run.get("stop_reason") == "provider_unreachable"]


# ---- housekeeping between runs --------------------------------------------------------------------------------------


def mem_available_gb() -> float | None:
    with suppress(OSError, ValueError):
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024 / 1024
    return None


def service_gb(status_fn=None) -> float:
    """Return memory held by shared Lean workers, or zero when the service is unavailable."""
    status = (
        status_fn()
        if status_fn is not None
        else lean_session.request({"op": "status", "protocol": lean_session.PROTOCOL}, 5, str(lean_session.socket_path()))
    )
    if not status or not status.get("ok"):
        return 0.0
    return sum(float(server.get("gb", 0.0)) for server in status.get("servers", []))


def close_idle_servers(request_fn=None) -> list[str]:
    """Close every Lean project no live run names; [] when the service is unavailable."""
    payload = {"op": "close_idle", "protocol": lean_session.PROTOCOL}
    reply = request_fn(payload, 30) if request_fn else lean_session.request(payload, 30, str(lean_session.socket_path()))
    return list(reply.get("closed", [])) if reply and reply.get("ok") else []


def proc_comm(pid: int) -> str | None:
    with suppress(OSError):
        return Path(f"/proc/{pid}/comm").read_text().strip()
    return None


def proc_cmdline(pid: int) -> str:
    with suppress(OSError):
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
    return ""


def proc_alive(pid: int) -> bool:
    """Exists and is not a zombie."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return False


def recorded_pids(directory: Path) -> tuple[list[int], list[int]]:
    """(pids, pgids) the run's session record names: the daemon, its workers and their process groups."""
    del directory  # runs own no Lean session: the service is machine-wide
    return [], []


def ours(pid: int, directory: Path, comm_fn=proc_comm, cmdline_fn=proc_cmdline) -> bool:
    """A recorded pid may have been reused: only Lean or lake qualifies. Runs own no Python helper any more (the
    Lean service is machine-wide and never a run's to stop)."""
    del directory, cmdline_fn
    return comm_fn(pid) in ("lean", "lake")


def lingering(directory: Path, comm_fn=proc_comm, cmdline_fn=proc_cmdline, alive_fn=proc_alive) -> list[int]:
    """Recorded Lean/lake/daemon pids of a finished run that are still alive."""
    pids, _ = recorded_pids(directory)
    return [pid for pid in pids if alive_fn(pid) and ours(pid, directory, comm_fn, cmdline_fn)]


def reap_run(
    directory: Path,
    *,
    comm_fn=proc_comm,
    cmdline_fn=proc_cmdline,
    alive_fn=proc_alive,
    kill_fn=os.kill,
    killpg_fn=os.killpg,
    sleep_fn=time.sleep,
    grace: float = 5.0,
) -> int:
    """Make sure the run's session daemon and every recorded Lean/lake process are gone. Only exact recorded PIDs
    and PGIDs are signalled, and only when /proc says they are still Lean, lake or that run's daemon. Returns how
    many leftovers it had to signal (0 for a run that cleaned up after itself)."""
    pids, pgids = recorded_pids(directory)

    def mine(pid: int) -> bool:
        return alive_fn(pid) and ours(pid, directory, comm_fn, cmdline_fn)

    live = [pid for pid in pids if mine(pid)]
    # A process group goes only when its leader is itself one of ours (the daemon and each worker lead their own).
    groups = [pgid for pgid in pgids if mine(pgid)]
    found = len(live) or len(groups)
    for number in (signal.SIGTERM, signal.SIGKILL):
        if not live and not groups:
            break
        for pgid in groups:
            with suppress(ProcessLookupError, PermissionError):
                killpg_fn(pgid, number)
        for pid in live:
            if mine(pid):
                with suppress(ProcessLookupError, PermissionError):
                    kill_fn(pid, number)
        if number == signal.SIGTERM:
            sleep_fn(grace)
            live, groups = [pid for pid in live if mine(pid)], [pgid for pgid in groups if mine(pgid)]
    return found


def sweep_candidate_dirs(root: Path, newer_than: float) -> int:
    """Remove temporary cold-compile directories (`arena-*`) a finished run left behind. Only called when no run is
    in flight, and only for directories created since the campaign started, so nothing else's is touched."""
    removed = 0
    with suppress(OSError):
        for item in root.glob("arena-*"):
            with suppress(OSError):
                if item.is_dir() and item.stat().st_mtime >= newer_than:
                    shutil.rmtree(item)
                    removed += 1
    return removed


class Housekeeping:
    """Cleanup after every run and a wait before the next: nothing of a finished run may still be using Lean or
    memory when another starts (the SharedDrive is NTFS/FUSE; stray Lean imports slow every later check)."""

    def __init__(
        self,
        min_free_gb: float = MIN_FREE_GB,
        max_wait: float = CLEANUP_WAIT_S,
        started: float | None = None,
        evaluations: Path = EVALUATIONS,
        *,
        mem_fn=mem_available_gb,
        service_gb_fn=service_gb,
        close_idle_fn=close_idle_servers,
        reap_fn=reap_run,
        lingering_fn=lingering,
        sweep_fn=sweep_candidate_dirs,
        sleep_fn=time.sleep,
        now_fn=time.monotonic,
        log=print,
    ):
        self.min_free_gb, self.max_wait, self.evaluations = min_free_gb, max_wait, evaluations
        self.started = time.time() if started is None else started
        self.mem_fn, self.service_gb_fn, self.close_idle_fn = mem_fn, service_gb_fn, close_idle_fn
        self.reap_fn, self.lingering_fn, self.sweep_fn = reap_fn, lingering_fn, sweep_fn
        self.sleep_fn, self.now_fn, self.log = sleep_fn, now_fn, log
        self.lock = threading.Lock()
        self.in_flight = 0
        self.finished: list[Path] = []
        self.cancel: threading.Event | None = None  # set: stop waiting (the operator stopped the campaign)

    def say(self, message: str) -> None:
        self.log(f"{time.strftime('%H:%M:%S')} {message}", flush=True) if self.log is print else self.log(message)

    def before_run(self, run_id: str) -> None:
        """Wait (printing progress) until no Lean process of a finished run remains and MemAvailable is at least
        `min_free_gb`. Alone, idle Lean service memory counts as free (closing it makes room) and the wait ends after
        `max_wait`; beside a live run only real MemAvailable counts and the wait has no deadline, because that run
        finishing is what frees memory (v7-check3 lost Binius to a second run admitted with 7.8 GB)."""
        deadline = self.now_fn() + self.max_wait
        last = None
        while True:
            with self.lock:
                alone = self.in_flight == 0
                finished = list(self.finished)
            stray = [pid for directory in finished for pid in self.lingering_fn(directory)]
            free = self.mem_fn()
            service = self.service_gb_fn() if alone else 0.0
            low = free is not None and free + service < self.min_free_gb
            shown = "?" if free is None else f"{free:.1f}"
            if (not stray and not low) or (self.cancel is not None and self.cancel.is_set()):
                break
            if not alone:
                deadline = self.now_fn() + self.max_wait
            elif self.now_fn() >= deadline:
                self.say(
                    f"cleanup: starting {run_id} anyway after {self.max_wait:.0f}s "
                    f"(Lean pids left {stray}, MemAvailable {shown} GB, Lean service {service:.1f} GB)"
                )
                break
            state = (tuple(stray), low, alone)
            if state != last:
                self.say(
                    f"waiting before {run_id}: {len(stray)} Lean process(es) of finished runs still alive, "
                    f"MemAvailable {shown} GB"
                    + (f" + idle Lean service {service:.1f} GB" if alone else " beside a live run")
                    + f" (need {self.min_free_gb:g} GB)"
                )
                last = state
            if alone and low:
                self.close_idle_fn()
            self.sleep_fn(5)
        with self.lock:
            self.in_flight += 1

    def release(self) -> None:
        """A run that `before_run` admitted but was never launched."""
        with self.lock:
            self.in_flight -= 1

    def after_run(self, run_id: str, directory: Path) -> None:
        reaped = self.reap_fn(directory)
        closed = self.close_idle_fn()
        with self.lock:
            self.in_flight -= 1
            self.finished.append(directory)
            idle = self.in_flight == 0
        swept = self.sweep_fn(self.evaluations, self.started) if idle else 0
        free = self.mem_fn()
        self.say(
            f"cleanup {run_id}: reaped {reaped}"
            + (f", closed Lean {', '.join(Path(name).name for name in closed)}" if closed else "")
            + (f", removed {swept} temporary dir(s)" if swept else "")
            + f", MemAvailable {'?' if free is None else f'{free:.1f}'} GB"
        )


def execute(
    spec: dict,
    limit: float,
    thinking: str,
    run_flags: list[str],
    logs: Path,
    expected: str,
    run_fn: Callable[..., Any] = subprocess.run,
    result_fn=None,
    housekeeping: Housekeeping | None = None,
    prewarm: scheduler.Prewarm | None = None,
    sampler: scheduler.ResourceSampler | None = None,
    on_finished=None,
    progress: Progress | None = None,
    stop: StopControl | None = None,
) -> dict:
    """One run; NotLaunched when the operator stopped the campaign before it started."""
    if result_fn is None:
        from arena.result import read_result as result_fn
    progress = progress or Progress()
    directory = RUNS / spec["run_id"]
    if spec.get("resume"):
        repairs, blockers = resume_repair.repair_run(directory, spec.get("limit_usd"))
        if repairs:
            progress.event(f"repair {spec['run_id']}: {resume_repair.describe(repairs)}")
        if blockers:
            progress.event(f"skipped {spec['run_id']}: resume still blocked after repairs: {'; '.join(blockers)}; continuing with the next run")
            raise NotLaunched(spec["run_id"])
    if housekeeping:
        housekeeping.before_run(spec["run_id"])
    if stop is not None and stop.requested:
        if housekeeping:
            housekeeping.release()
        raise NotLaunched(spec["run_id"])
    started = time.monotonic()
    if prewarm:
        prewarm.started(spec)
    if sampler:
        sampler.run_started()
    where = f"row {spec['row']}" + (f", lane {spec['lane']}" if spec.get("lane") else "")
    progress.event(f"start  {spec['run_id']} ({where})")
    try:
        with (logs / f"{spec['run_id']}.log").open("w") as log:
            proc = run_fn(
                command(spec, spec.get("limit_usd", limit), thinking, run_flags),
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                **({} if stop is None else {"stop": stop}),
            )
    finally:
        elapsed = time.monotonic() - started
        if sampler:
            sampler.run_finished()
        if prewarm:
            prewarm.finished(spec, elapsed)
        if on_finished:
            on_finished(spec)
        if housekeeping:
            housekeeping.after_run(spec["run_id"], directory)
    verb = "stopped" if stop is not None and stop.requested and proc.returncode != 0 else "done  "
    config_path = directory / "run-config.json"
    packet_sha = json.loads(config_path.read_text()).get("packet_sha256") if config_path.exists() else None
    result = result_fn(directory) if directory.exists() else None
    row = run_row(spec, result, proc.returncode, packet_sha, expected, directory if directory.exists() else None)
    where = f"row {spec['row']}" + (f", lane {spec['lane']}" if spec.get("lane") else "")
    progress.event(
        f"{verb} {spec['run_id']} ({where}, exit {proc.returncode}): "
        f"stop reason {row['stop_reason'] or 'none'}, spend ${row['spent_usd'] or 0:.4f}"
        + (f" (+{row['unknown_cost_requests']} requests of unknown cost)" if row.get("unknown_cost_requests") else "")
    )
    if proc.returncode == LEAN_UNHEALTHY_EXIT:
        progress.event(f"skipped {spec['run_id']}: Lean unhealthy, no model spend; continuing with the next row")
    return row


@dataclass(frozen=True, kw_only=True)
class CampaignOptions(RunSettings):  # thinking, cards, code_mode: forwarded to every run
    # The defaults are the submission configuration: `arena campaign` alone runs every row of the benchmark.
    prefix: str = "final"
    profile: Literal[PROFILES] | None = None  # default openrouter (a resume keeps its runs' own); models.yaml `profiles`: every run's orchestrator and worker models
    cards: Annotated[bool, Parameter(negative="--no-cards")] = True
    code_mode: str = "sol"
    all_toolchains: Annotated[bool, Parameter(negative="--no-all-toolchains")] = True
    benchmark: Path | None = None  # a JSONL of rows (a `name` field each); default: pyproject.toml [tool.arena] benchmark
    agent_dir: Path | None = None  # one lane: the source Pi agent dir every run seeds from; default `.pi-agent` in the repo
    lean_workers: int | None = None  # Lean model workers (per run and machine-wide); default: automatic from CPUs and free memory
    lanes: Path | None = None  # a YAML list of `{name, agent_dir}`; lanes run concurrently, rows split across them
    resume: Annotated[list[str] | None, Parameter(consume_multiple=True, negative=())] = None  # --resume alone: every stopped run of the prefix
    rows: str | None = None
    replicates: int | None = None
    limit_usd: float | None = None
    jobs: int | None = None
    min_free_gb: float = MIN_FREE_GB
    cleanup_wait: float = CLEANUP_WAIT_S
    prewarm_minutes: float = 0  # >0 opens the next row's Lean early; off: only live runs hold memory
    dry_run: bool = False
    show_commands: bool = False  # with --dry-run: print every per-run `arena run` command instead of the short plan
    json: bool = False
    plain: bool = False


_SCOPED_ENV = (engine.BENCHMARK_ENV, "ARENA_RUN_LEAN_WORKERS", "ARENA_MACHINE_MAX_WORKERS", engine.ALL_TOOLCHAINS_ENV)


def cli_execute(options: CampaignOptions) -> int:
    """Execute a typed campaign request. The environment it sets for its child runs is restored when it returns,
    so one campaign (or test) never leaks a benchmark path or worker count into the next."""
    saved = {key: os.environ.get(key) for key in _SCOPED_ENV}
    try:
        return _cli_execute(options)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _cli_execute(options: CampaignOptions) -> int:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(line_buffering=True)
    if options.benchmark:
        if not options.benchmark.is_file():
            print(f"--benchmark {options.benchmark} is not a file", file=sys.stderr)
            return 2
        os.environ[engine.BENCHMARK_ENV] = str(options.benchmark.resolve())  # every child run reads it too
    if options.lean_workers:
        os.environ["ARENA_RUN_LEAN_WORKERS"] = os.environ["ARENA_MACHINE_MAX_WORKERS"] = str(options.lean_workers)
    args = SimpleNamespace(**asdict(options))
    resuming = options.resume is not None
    if not resuming and not args.profile:
        args.profile = "openrouter"
    if not args.agent_dir and not args.lanes:
        args.agent_dir = ROOT / ".pi-agent"
        args.agent_dir.mkdir(exist_ok=True)
    run_flags = [
        *("--cards",) * options.cards,
        *("--code-mode", options.code_mode) * (options.code_mode != "off"),
        *("--all-toolchains",) * options.all_toolchains,
        *[item for path in options.pi_extension for item in ("--pi-extension", str(path))],
    ]
    resume_limit = args.limit_usd
    for name, default in (("replicates", 1), ("limit_usd", CONFIG["spend_limit_usd"]), ("jobs", 1)):
        if getattr(args, name) is None:
            setattr(args, name, default)
    if bool(args.agent_dir) == bool(args.lanes):
        print("give exactly one of --agent-dir PATH (one lane) or --lanes FILE", file=sys.stderr)
        return 2
    try:
        lanes = read_lanes(args.lanes) if args.lanes else read_lanes_single(args.agent_dir)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    if args.lanes and args.jobs > 1:
        print("--jobs does not combine with --lanes: each lane runs one run at a time", file=sys.stderr)
        return 2
    if args.resume:
        if args.rows:
            print("--resume takes its rows from the runs themselves; drop --rows", file=sys.stderr)
            return 2
    elif not args.rows:
        args.rows = ",".join(json.loads(line)["name"] for line in engine.benchmark_path().read_text().splitlines() if line.strip())
    if not 0 < args.limit_usd <= CONFIG["spend_limit_usd"]:
        print(f"--limit-usd must be above 0 and at most {CONFIG['spend_limit_usd']:g}", file=sys.stderr)
        return 2
    if args.jobs < 1:
        print("--jobs must be at least 1", file=sys.stderr)
        return 2
    if args.prewarm_minutes < 0:
        print("--prewarm-minutes must be at least 0", file=sys.stderr)
        return 2
    if resuming:
        skipped_done: list[str] = []
        fresh_rows: list[str] = []
        resume_ids = list(args.resume)
        if not resume_ids:
            wanted = [r for r in args.rows.split(",") if r]
            resume_ids, fresh_rows, skipped_done = discover_runs(args.prefix, wanted)
        try:
            specs = resume_specs(resume_ids, lanes, resume_limit, args.profile)
        except (RunSchemaError, OSError) as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
        if len({spec["profile"] for spec in specs}) > 1 or len(set(resume_ids)) != len(resume_ids):
            print("--resume needs distinct runs that share one profile; pass --profile to continue them under one", file=sys.stderr)
            return 2
        args.profile = args.profile or (specs[0]["profile"] if specs else "openrouter")
        if fresh_rows:
            try:
                fresh = assign_lanes(plan(args.prefix, fresh_rows, args.profile, 1,
                                          group_of=lambda name: scheduler.row_group(engine.problem(name))), lanes)
            except ValueError as error:
                print(error, file=sys.stderr)
                return 2
            specs = [{**spec, "lane": lanes[n % len(lanes)]["name"], "agent_dir": lanes[n % len(lanes)]["agent_dir"]}
                     for n, spec in enumerate(specs + fresh)]
        if not args.rows:
            args.rows = ",".join(dict.fromkeys(spec["row"] for spec in specs))
        if not args.resume:
            print(f"resume {args.prefix}: {len(resume_ids)} stopped runs to resume, {len(fresh_rows)} rows to start, "
                  f"{len(skipped_done)} rows already done")
            if not specs:
                print("nothing to do")
                return 0
        rows = list(dict.fromkeys(spec["row"] for spec in specs))
        args.replicates = max(Counter(spec["row"] for spec in specs).values())
    else:
        rows = [r for r in args.rows.split(",") if r]
        try:
            specs = plan(
                args.prefix,
                rows,
                args.profile,
                args.replicates,
                # Rows sharing toolchains run next to each other.
                group_of=lambda name: scheduler.row_group(engine.problem(name)),
            )
        except ValueError as error:
            print(error, file=sys.stderr)
            return 2
        specs = assign_lanes(specs, lanes)
    orchestrator, worker = model_config.profile_models(args.profile, CONFIG)
    models = [orchestrator]  # the models a campaign compares: the profile's orchestrator
    lines = plain_plan(args, rows, lanes, specs, run_flags, orchestrator, worker)
    overview = campaign_plan(args, rows, lanes, specs, run_flags)
    if args.dry_run and not args.show_commands:
        for line in short_plan(args, rows, lanes, specs, orchestrator, worker):
            print(line)
    elif args.dry_run and live.enabled(args.plain):
        # The panel is the plan, including the lane table and every command.
        print(lines[0])
        Console().print(live.plan_panel(args.prefix, overview, commands=None))
    elif not live.enabled(args.plain):
        for line in lines:
            print(line)
    if args.dry_run:
        return 0
    if options.all_toolchains:
        os.environ[engine.ALL_TOOLCHAINS_ENV] = "1"  # the holds and pre-warms below cover every toolchain too
    clashes = [spec["run_id"] for spec in specs if not spec.get("resume") and (RUNS / spec["run_id"]).exists()]
    if clashes:
        print(f"run IDs already exist: {', '.join(clashes)}", file=sys.stderr)
        return 2
    lock = scheduler.CampaignLock()
    try:
        lock_info = lock.acquire({"prefix": args.prefix, "argv": sys.argv})
    except scheduler.CampaignLocked as error:
        print(error, file=sys.stderr)
        return 1
    try:
        return _run_campaign(args, rows, models, specs, run_flags, lock_info, pending=lines)
    finally:
        lock.release()


def summary_lines(prefix: str, report: dict) -> list[str]:
    """The final table as plain lines for the campaign log."""
    return [
        f"Campaign {prefix}",
        *(
            f"{group['row']} {group['model']} runs {group['replicates']} "
            f"verified {group['verified_runs']} spend ${group['spent_usd']['total']:.4f}"
            for group in report["groups"]
        ),
    ]


def _short(path) -> str:
    path = str(path)
    return os.path.relpath(path, ROOT) if path.startswith(f"{ROOT}/") else path


def machine_readings() -> tuple[int, int, float, float]:
    """(logical CPUs, physical cores, MemAvailable GB, free disk GB under runs/)."""
    logical = os.cpu_count() or 1
    try:
        pairs, physical_id = set(), ""
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "physical id":
                physical_id = value.strip()
            elif key.strip() == "core id":
                pairs.add((physical_id, value.strip()))
        cores = len(pairs) or logical
    except OSError:
        cores = logical
    try:
        meminfo = {line.split(":", 1)[0]: int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()}
        memory = meminfo["MemAvailable"] / 1024 / 1024
    except (OSError, ValueError, KeyError, IndexError):
        memory = 0.0
    probe = RUNS if RUNS.exists() else ROOT
    return logical, cores, memory, shutil.disk_usage(probe).free / 1024**3


RUN_WORKERS = 5  # Lean workers one run needs to avoid queueing (Sol plus four helpers); fewer slowed our runs


def machine_lines() -> list[str]:
    """What this machine can carry: Lean workers per run, and --jobs 2 only when both runs still get RUN_WORKERS
    model workers plus a background worker each."""
    cpus, cores, memory, disk = machine_readings()
    workers = lean_session.workers_for(cpus, memory)
    need_cpus = 2 * RUN_WORKERS + 1
    need_memory = lean_session.RESERVE_GB + 2 * (RUN_WORKERS + 1) * lean_session.WORKER_GB
    if cpus >= need_cpus and memory >= need_memory:
        suggestion = f"Suggested: --jobs 2 --lean-workers {RUN_WORKERS} (2 runs at once, {RUN_WORKERS} Lean workers each)"
    else:
        suggestion = (f"Suggested: 1 run at a time with {workers} Lean workers (the defaults). "
                      f"2 runs at once need {need_cpus}+ CPUs and {need_memory:.0f}+ GB available, so keep --jobs 1")
    lines = [f"Machine: {cpus} CPUs ({cores} cores), {memory:.1f} GB memory available, {disk:.0f} GB free disk", suggestion]
    if memory < 12 or disk < 20:
        lines.append("Warning: " + "; ".join(
            ([f"only {memory:.1f} GB memory available (under 12 GB)"] if memory < 12 else [])
            + ([f"only {disk:.0f} GB free disk (under 20 GB)"] if disk < 20 else [])))
    return lines


def short_plan(args, rows, lanes, specs, orchestrator, worker) -> list[str]:
    """The default dry-run text: what the campaign will do in a handful of lines."""
    config = model_config.load()["models"]
    named = lambda model: re.sub(r" \d{4}(?= )", "", config[model].get("name") or model)  # noqa: E731
    workers = os.environ.get("ARENA_RUN_LEAN_WORKERS") or str(lean_session.auto_workers())
    pace = f"{len(lanes)} lanes at a time" if len(lanes) > 1 else "one at a time"
    source = os.environ.get(engine.BENCHMARK_ENV) or str(engine.benchmark_path())
    source = _short(source)
    shown = ", ".join(rows[:3]) + (f", ... (+{len(rows) - 3} more)" if len(rows) > 3 else "")
    count = (
        f"{len(specs)} runs ({sum(1 for s in specs if s.get('resume'))} resumed)"
        if args.resume is not None
        else f"{len(rows)} rows from {source}, {args.replicates} run{'s' * (args.replicates != 1)} each"
    )
    return [
        f"Plan: {count}, {pace}",
        f"Models: orchestrator {named(orchestrator)}, {model_config.WORKER_SLOTS} workers {named(worker)}",
        f"Budget: ${args.limit_usd:.2f} per run, at most ${worst_case_usd(specs, args.limit_usd):.2f} in total",
        f"Settings: strategy cards {'on' if args.cards else 'off'}, code mode {args.code_mode}, "
        f"{'all' if args.all_toolchains else 'primary'} toolchains, Lean workers "
        f"{'auto' if not os.environ.get('ARENA_RUN_LEAN_WORKERS') else workers} ({workers} on this machine)",
        f"Pi agent dir: {', '.join(_short(lane['agent_dir']) for lane in lanes)}   "
        f"Results: {_short(RUNS)}/{args.prefix}-<row>-...",
        f"Rows: {shown}",
        *machine_lines(),
        "Add `--show-commands` to print the per-run `arena run ...` lines.",
    ]


def plain_plan(args, rows, lanes, specs, run_flags, orchestrator, worker) -> list[str]:
    """The plain plan lines. A terminal dry run shows the same facts as a panel; these lines stay the `--plain` output."""
    planned = f"planned spend ${worst_case_usd(specs, args.limit_usd):.2f}"
    if args.resume is not None:
        count = f"{len(specs)} runs ({sum(1 for s in specs if s.get('resume'))} resumed), profile {args.profile}, {len(lanes)} lane(s) at a time; {planned}"
    else:
        count = (
            f"{len(specs)} runs ({len(rows)} rows x {args.replicates} replicates, profile {args.profile}, "
            f"{len(lanes)} lane(s) at a time); limit ${args.limit_usd:g} each; {planned}"
        )
    lane_blocks = [
        [
            f"lane {lane['name']}:",
            *("  " + run_command(spec, args, run_flags) for spec in specs if spec["lane"] == lane["name"]),
        ]
        for lane in lanes
    ]
    return [
        f"profile {args.profile}: orchestrator {orchestrator}, worker {worker}",
        count,
        "lanes:",
        *(f"  {lane['name']} -> {lane['agent_dir']}" for lane in lanes),
        *(line for block in lane_blocks for line in block),
    ]


def run_command(spec: dict, args, run_flags: list[str]) -> str:
    return "arena run " + shlex.join(command(spec, spec.get("limit_usd", args.limit_usd), args.thinking, run_flags)[4:])


def campaign_plan(args, rows, lanes, specs, run_flags) -> live.CampaignPlan:
    return live.CampaignPlan(
        runs=len(specs),
        rows=len(rows),
        profile=args.profile,
        replicates=args.replicates,
        jobs=args.jobs,
        limit_usd=args.limit_usd,
        planned_usd=worst_case_usd(specs, args.limit_usd),
        commands=[run_command(spec, args, run_flags) for spec in specs],
        lanes=lanes,
    )


def _run_campaign(
    args,
    rows,
    models,
    specs,
    run_flags,
    lock_info,
    run_fn=run_child,
    console: Console | None = None,
    log=None,
    pending: list[str] | None = None,
) -> int:
    """Pre-spend checks, then the runs, then the report. A terminal shows one live view; otherwise plain lines."""
    board = live.start_campaign(
        args.prefix,
        specs,
        RUNS,
        args.limit_usd,
        plan=campaign_plan(args, rows, _lanes_of(specs), specs, run_flags),
        plain=getattr(args, "plain", False),
        console=console,
    )
    progress = Progress(board, log)
    for line in pending or []:
        progress.record(line)
    stop = StopControl(progress)
    try:
        return _campaign_body(args, rows, models, specs, run_flags, lock_info, run_fn, progress, stop)
    finally:
        stop.restore()
        progress.close()
        if progress._owns_log and progress.log is not None:
            progress.log.close()


def _lanes_of(specs: list[dict]) -> list[dict]:
    seen = []
    for spec in specs:
        lane = {"name": spec.get("lane", ""), "agent_dir": spec.get("agent_dir", "")}
        if spec.get("lane") and lane not in seen:
            seen.append(lane)
    return seen


def _campaign_body(
    args, rows, models, specs, run_flags, lock_info, run_fn, progress: Progress, stop: StopControl
) -> int:
    board = progress.board
    out = RUNS / f"{args.prefix}-campaign"
    settings = {
        "prefix": args.prefix,
        "rows": rows,
        "profile": args.profile,
        "models": models,
        "replicates": args.replicates,
        "jobs": args.jobs,
        "lanes": {spec["lane"]: spec["agent_dir"] for spec in specs if "lane" in spec},
        "limit_usd": args.limit_usd,
        "thinking": args.thinking,
        "min_free_gb": args.min_free_gb,
        "cleanup_wait_s": args.cleanup_wait,
        "prewarm_minutes": args.prewarm_minutes,
        "order": [spec["run_id"] for spec in specs],
        "started": lock_info["started"],
        "cpu_count": os.cpu_count(),
        "mem_total_gb": scheduler.mem_total_default(),
        "lock": lock_info,
    }
    try:
        check_indexes(rows)
        expected = check_packets(rows, progress=progress, team=model_config.profile_models(args.profile, CONFIG))
    except CampaignAbort as error:
        progress.record(f"aborted before any paid run: {error}")
        progress.close()
        print(f"aborted before any paid run: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        if board is not None:
            board.steps_interrupted()
        progress.record("interrupted before any paid run; nothing was launched")
        progress.close()
        print("interrupted before any paid run; nothing was launched", file=sys.stderr)
        return 130
    out.mkdir(parents=True, exist_ok=True)
    if progress.log is None:
        progress.attach(CampaignLog(out / "campaign.log"))
    campaign_path = out / "campaign.json"
    campaign_path.write_text(json.dumps({"settings": settings}, indent=2) + "\n")
    row_order = list(dict.fromkeys(spec["row"] for spec in specs))
    housekeeping = Housekeeping(args.min_free_gb, args.cleanup_wait)
    housekeeping.log = progress.event
    housekeeping.cancel = stop.event
    # From here on Ctrl+C is an operator stop (StopControl), never a KeyboardInterrupt.
    stop.install()
    sampler = scheduler.ResourceSampler()
    sampler.start()
    prewarm = (
        scheduler.Prewarm(
            row_order,
            args.replicates * len(models),
            lead_s=60 * args.prewarm_minutes,
            warm_fn=lambda name: _warm_row(name),
        )
        if args.prewarm_minutes > 0
        else None
    )
    completed: dict[str, int] = dict.fromkeys(rows, 0)
    planned_per_row = Counter(spec["row"] for spec in specs)
    finished_lock = threading.Lock()
    hold = None
    stop_helpers = threading.Event()
    helper_thread = None
    try:
        row_info = [(name, scheduler.row_projects(engine.problem(name))) for name in row_order]
        try:
            socket_path = lean_session.ensure_service()
            os.environ[lean_session.ENV] = socket_path
            hold = scheduler.HoldKeeper(
                f"campaign-{args.prefix}-{os.getpid()}",
                os.getpid(),
                lambda payload, timeout: lean_session.request(payload, timeout, path=socket_path),
            )
            # Holding queued rows keeps their toolchains in memory between runs; only pre-warming needs that.
            hold.start(row_info if prewarm else [])
        except Exception as error:
            message = f"error: Lean service hold unavailable ({error}); campaign not started"
            progress.record(message)
            raise SystemExit(message) from error
        if prewarm:

            def poll_prewarm():
                while not stop_helpers.wait(30):
                    next_row = prewarm.due(time.monotonic())
                    if next_row:
                        try:
                            prewarm.warm_fn(next_row)
                        except Exception as error:
                            progress.note(f"pre-warm {next_row} failed: {error}")

            helper_thread = threading.Thread(target=poll_prewarm, daemon=True)
            helper_thread.start()

        def finished(spec):
            with finished_lock:
                completed[spec["row"]] += 1
                last = completed[spec["row"]] == planned_per_row[spec["row"]]
            if last and hold:
                hold.row_finished(spec["row"])

        def tracked(spec):
            if stop.requested:
                if board:
                    board.run_skipped(spec)
                return None
            if board:
                board.run_started(spec)
            exit_code, launched = None, True
            try:
                row = execute(
                    spec,
                    args.limit_usd,
                    args.thinking,
                    run_flags,
                    out,
                    spec.get("packet_sha256") or expected.get(f'{spec["row"]}|{spec["model"]}', expected[spec["row"]]),
                    housekeeping=housekeeping,
                    prewarm=prewarm,
                    sampler=sampler,
                    on_finished=finished,
                    run_fn=run_fn,
                    progress=progress,
                    stop=stop,
                )
            except NotLaunched:
                launched = False
                return None
            else:
                exit_code = row["exit_code"]
                return row
            finally:
                if board and launched:
                    board.run_finished(spec, exit_code, stopped=stop.requested)
                elif board:
                    board.run_skipped(spec)

        # The runs' own stdout goes to their log files.
        lane_names = list(dict.fromkeys(spec.get("lane") for spec in specs))

        def run_batch(pool, batch):
            """One lane: its runs in turn, up to --jobs at a time. Several lanes: each lane one run at a time,
            the lanes side by side."""
            if len(lane_names) == 1:
                return list(pool.map(tracked, batch))
            per_lane = [[spec for spec in batch if spec.get("lane") == name] for name in lane_names]
            futures = [pool.submit(lambda items: [tracked(spec) for spec in items], items) for items in per_lane]
            done = {
                spec["run_id"]: result
                for items, future in zip(per_lane, futures, strict=True)
                for spec, result in zip(items, future.result(), strict=True)
            }
            return [done[spec["run_id"]] for spec in batch]

        with ThreadPoolExecutor(max_workers=args.jobs if len(lane_names) == 1 else len(lane_names)) as pool:
            results = run_batch(pool, specs)
            # A row the Lean gate refused before any model spend (memory, a cold toolchain) gets one more turn at
            # the end of the queue, when the machine is quieter; its first attempt stays in the report.
            retries = requeue_specs(specs, results) if not stop.requested else []
            for spec in retries:
                progress.event(f"requeue {spec['run_id']}: Lean refused the first attempt before any spend")
                if board:
                    board.add_run(spec)
            results += run_batch(pool, retries) if retries else []
            planned = len(specs) + len(retries)
        runs = [row for row in results if row is not None]
    finally:
        stop_helpers.set()
        if helper_thread:
            helper_thread.join()
        if hold:
            hold.close()
        observed = sampler.stop()
    if stop.requested:
        stopped = [row for row in runs if row["exit_code"] != 0]
        result_paths = [str(RUNS / row["run_id"] / "result.json") for row in stopped]
        message = (
            f"stopped by operator: {len(stopped)} run(s) stopped, {planned - len(runs)} never launched, "
            f"${sum(row['spent_usd'] or 0 for row in runs):.4f} spent"
        )
        shown = message + (f"; results: {', '.join(result_paths)}" if result_paths else "")
        progress.record(shown)
        if not (board is not None and board.set_notice(message)):
            print(shown, flush=True)
    progress.close()
    report: dict = {
        "limit_usd": args.limit_usd,
        "prefix": args.prefix,
        **aggregate(runs, expected),
        "lean_unhealthy_runs": [run["run_id"] for run in lean_unhealthy_rows(runs)],
        "provider_unreachable_runs": [run["run_id"] for run in provider_unreachable_rows(runs)],
        "settings": settings,
        "observed": observed,
    }
    campaign_path.write_text(json.dumps(report, indent=2) + "\n")
    (out / "campaign.txt").write_text(render(report))
    if args.json:
        encoded = json.dumps(report, ensure_ascii=False)
        progress.record(encoded)
        print(encoded)
    else:
        for line in summary_lines(args.prefix, report):
            progress.record(line)
        table = Table(title=f"Campaign {args.prefix}")
        table.add_column("Row")
        table.add_column("Model")
        table.add_column("Runs")
        table.add_column("Verified")
        table.add_column("Spend")
        for group in report["groups"]:
            table.add_row(
                group["row"],
                group["model"],
                str(group["replicates"]),
                str(group["verified_runs"]),
                f"${group['spent_usd']['total']:.4f}",
            )
        Console().print(table)
    if stop.requested:
        return 130
    if not report["identical_packets"]:
        progress.record("Packets differ between runs; the comparison is not valid.")
        print("Packets differ between runs; the comparison is not valid.", file=sys.stderr)
        return 1
    return 0


def _warm_row(name: str) -> None:
    row = engine.problem(name)
    primary_version, primary_commit = engine.measure_version(row)
    result = engine.warm_session(row, primary_version, primary_commit, slots=1, lane="model")
    if _warm_refused(result):
        print(f"pre-warm {name}: {result}", flush=True)
    for version, commit in engine.other_versions(row):
        result = engine.warm_session(row, version, commit, 1, lane="background")
        if _warm_refused(result):
            print(f"pre-warm {name} {version}: {result}", flush=True)


def _warm_refused(result: dict | None) -> bool:
    if result is None:
        return False
    failures = [str(item) for item in result.get("failed", [])]
    failures.append(str(result.get("reason", "")))
    return any("no room for a Lean worker" in failure for failure in failures)
