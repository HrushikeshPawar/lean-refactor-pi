"""Run one fresh, budgeted Arena theorem session through Pi's JSON mode."""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Literal

from cyclopts import Parameter

from arena import campaign, engine, lean_health, lean_session, orchestration, resume_repair, run_control, text
from arena import models as model_config
from arena.campaign import _runtime_event, autocheck, final_toolchain_check, init, packet, run_dir, submission
from arena.cli import live
from arena.coordinator import Coordinator
from arena.engine import ROOT
from arena.provenance import code_version
from arena.result import render_lines, write_result
from arena.run_control import run_threshold
from arena.run_dir import RunSchemaError, open_run
from arena.skill import skill_hash, skill_prompt

SYSTEM_PROMPT = text.render("messages/run.system_prompt")


# Every per-model fact (prices, windows, output limits, compaction, timeout, thinking levels) lives in models.yaml.
CONFIG = model_config.load()
MODELS = model_config.models()
PROFILES = model_config.profile_names()
# --code-mode: which actors get the `run` tool. "off" adds nothing to any run.
CODE_MODES = ("off", "sol", "workers", "all")
# After Pi exits, pending full checks get this long before the submission is chosen.
DRAIN_S = 180  # wall-clock cap on the closing drain; candidates left unchecked are recorded in the summary
# How long Pi gets to finish an in-flight evaluation and write cost.json after a stop request.
STOP_GRACE_S = 45
THINKING_LEVELS = tuple(CONFIG["thinking"]["levels"])
_tool_started: dict[str, float] = {}
_request_count = 0
_tool_result_count = 0
_retry_count = 0
# The live terminal view while Pi runs; None means plain lines (not a TTY, --plain or ARENA_PLAIN=1).
_LIVE: live.RunDisplay | None = None
_LIVE_STREAMS: tuple | None = None  # the real (stdout, stderr) while the live view owns them
# Pi's stderr lines shown as events while the live view is up; every line also goes to pi-stderr.log.
PI_STDERR_SHOWN = ("alarm]", "[arena-restart]", "[arena-memory]")


class _LiveSink:
    """While the live view is up, whole lines written to stdout or stderr become events in its panel (nothing is
    printed over the layout). Once the view is gone, text goes to the real stream."""

    def __init__(self, stream):
        self.stream, self.partial = stream, ""

    def write(self, data: str) -> int:
        self.partial += data
        *done, self.partial = self.partial.split("\n")
        for line in done:
            if line.strip():
                emit(line)
        return len(data)

    def flush(self) -> None:
        pass

    def __getattr__(self, name):
        return getattr(self.stream, name)


def emit(text_line: str) -> None:
    """One operator line: in the live panel when it is up, else the setup panel or plain output."""
    line = text_line if text_line.startswith("[") else f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] {text_line}"
    if _LIVE is None or not _LIVE.line(line):
        stream = _LIVE_STREAMS[1] if _LIVE_STREAMS else sys.stdout
        print(line, file=stream, flush=True)


class _Setup:
    """The setup phase (Lean session, health gate) in a small live panel; its lines are shown again inside the run
    view once Pi starts. Plain output when the panel cannot start."""

    def __init__(self, run_id: str):
        from rich.console import Console
        from rich.live import Live
        from rich.panel import Panel
        from rich.text import Text

        self.lines: list[str] = []
        self.saved = (sys.stdout, sys.stderr)
        self.started = time.monotonic()
        console = Console(file=sys.stdout)

        def render():
            seconds = int(time.monotonic() - self.started)
            body = Text("\n".join(self.lines[-12:]) or "starting", overflow="ellipsis", no_wrap=True)
            return Panel(body, title=f"arena run {run_id} · starting · {seconds}s", title_align="left", border_style="cyan")

        self.live: Live | None = None
        try:
            self.live = Live(get_renderable=render, console=console, refresh_per_second=4, transient=True)
            self.live.start()
        except Exception:  # the panel is cosmetic: fall back to plain lines
            self.live = None
        passthrough = self.live is None
        sys.stdout = _Echo(sys.stdout, self.lines, passthrough)
        sys.stderr = _Echo(sys.stderr, self.lines, passthrough)

    def restore(self) -> list[str]:
        sys.stdout, sys.stderr = self.saved
        held = self.live is not None
        if self.live is not None:
            with contextlib.suppress(Exception):
                self.live.stop()
        return self.lines if held else []


class _Echo:
    """Keeps each complete line written to a stream; with `passthrough` the text also reaches the stream."""

    def __init__(self, stream, lines: list[str], passthrough: bool):
        self.stream, self.lines, self.partial, self.passthrough = stream, lines, "", passthrough

    def write(self, data: str) -> int:
        self.partial += data
        *done, self.partial = self.partial.split("\n")
        self.lines.extend(line for line in done if line.strip())
        return self.stream.write(data) if self.passthrough else len(data)

    def flush(self) -> None:
        if self.passthrough:
            self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


_SETUP: _Setup | None = None


def _phase_note(event: dict) -> str | None:
    """A concise human line for a runtime event worth showing; None for the rest (they stay in the ledger)."""
    if event.get("kind") != "phase":
        return None
    phase, status = event.get("phase"), event.get("status")
    seconds = event.get("seconds")
    took = f" in {seconds:.1f} s" if isinstance(seconds, (int, float)) else ""
    if phase == "cold_verify":
        node = str(event.get("proof_id") or "?")[:8]
        if status == "start":
            return f"cold verify {node} started"
        if status == "error":
            return f"cold verify {node}: not confirmed{took} ({str(event.get('error') or 'error')[:80]})"
        return f"cold verify {node}: {'confirmed' if event.get('confirmed') else 'not confirmed'}{took}"
    if phase == "closing_drain":
        if status == "start":
            return "closing drain: finishing queued checks"
        return f"closing drain {'failed' if status == 'error' else 'done'}{took}; {event.get('remaining', 0)} left"
    return None


def _phase_sink(directory: Path, event: dict) -> None:
    note = _phase_note(event)
    if note:
        emit(note)


def drain_pi_stderr(stream, path: Path) -> None:
    """Pi's stderr bypasses the live view's redirect (it is another process), so a raw line would break the
    screen. Keep every line in pi-stderr.log; show alarms as events, or print all of them when output is plain."""
    with path.open("a") as log:
        for line in stream:
            log.write(line)
            log.flush()
            line = line.rstrip("\n")
            if _LIVE is None:
                print(line, file=sys.stderr, flush=True)
            elif any(mark in line for mark in PI_STDERR_SHOWN):
                _LIVE.line(f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] {line[:160]}")


def pi_settings(args, config: dict) -> dict:
    """Build the complete project settings file from the selected model and central config."""
    model = config["models"][args.model]
    timeout = config["provider_timeout_ms"]
    retry = config["retry"]
    compaction = model["compaction"]
    return {
        "compaction": {
            "enabled": True,
            "keepRecentTokens": compaction["keep_recent_tokens"],
            "reserveTokens": max(0, model["context_window"] - compaction["at_tokens"]),
        },
        "autoEnableCodemode": False,
        "httpIdleTimeoutMs": timeout,
        "retry": {
            "enabled": True,
            "maxRetries": retry["max_retries"],
            "baseDelayMs": retry["base_delay_ms"],
            "maxAgentDelayMs": retry["max_delay_ms"],
            "provider": {"timeoutMs": timeout, "maxRetries": 0},
        },
    }


def seed_agent_dir(target: Path, source: Path, provider: str, model_id: str, max_tokens: int) -> Path:
    """A Pi agent directory that links every entry of `source` except models.json, which becomes the
    operator's models.json plus a maxTokens override for the run model (so a turn cut at the run's
    output ceiling is not "recoverable" and stays in history)."""
    target.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        for entry in source.iterdir():
            link = target / entry.name
            if entry.name == "models.json":
                continue
            if link.is_symlink() and link.resolve() != entry.resolve():
                link.unlink()  # a resume on another agent dir must not keep the old links
            if not link.exists() and not link.is_symlink():
                link.symlink_to(entry)
    user = source / "models.json"
    merged = json.loads(user.read_text()) if user.is_file() else {}
    overrides = merged.setdefault("providers", {}).setdefault(provider, {}).setdefault("modelOverrides", {})
    overrides.setdefault(model_id, {})["maxTokens"] = max_tokens
    (target / "models.json").write_text(json.dumps(merged, indent=2) + "\n")
    return target


def attempt_has_model_error(event_log: Path, offset: int, intentional_stop: bool = False) -> bool:
    """Ignore the request the spend-limit stop cuts off (its error reads "aborted" or "Connection error.") and errors Pi's retry loop recovered."""
    pending_error = False
    with event_log.open("rb") as events:
        events.seek(offset)
        for line in events:
            event = json.loads(line)
            if event.get("type") == "message_end":
                message = event.get("message", {})
                if message.get("role") == "assistant" and message.get("stopReason") in ("error", "aborted"):
                    pending_error = not intentional_stop
                elif message.get("role") == "assistant" and message.get("stopReason") in ("stop", "toolUse"):
                    pending_error = False
            elif event.get("type") == "auto_retry_end" and event.get("success"):
                pending_error = False
    return pending_error


def log_event(event: dict) -> None:
    global _request_count, _tool_result_count, _retry_count
    kind = event.get("type")
    note = None
    if kind == "tool_execution_start":
        name = event.get("toolName", "tool")
        if name == "compile":
            args = event.get("args") or {}
            _tool_started[event.get("toolCallId", "")] = time.monotonic()
            parent = args.get("base") or args.get("from") or "?"
            note = f"{name} started drafts={len(args.get('drafts') or [])} base={str(parent)[:12]}"
    elif kind == "tool_execution_end":
        _tool_result_count += 1
        name = event.get("toolName", "tool")
        started = _tool_started.pop(event.get("toolCallId", ""), None)
        elapsed = f" in {time.monotonic() - started:.1f}s" if started is not None else ""
        if name == "compile":
            content = event.get("result", {}).get("content") or []
            detail = content[0].get("text", "") if content else ""
            note = f"compile{elapsed}: {detail[:180]}" if detail else f"compile{elapsed} completed"
        elif event.get("isError"):
            note = f"tool {name} returned an error"
        elif note is None:
            note = f"tool result #{_tool_result_count} {name} ok"
    elif kind == "message_end":
        message = event.get("message", {})
        if message.get("role") == "assistant":
            usage = message.get("usage") or {}
            if usage.get("totalTokens") or message.get("errorMessage"):
                _request_count += 1
            note = (
                f"provider response #{_request_count} model {message.get('stopReason', '?')} "
                f"output={usage.get('output', 0)} cache-read={usage.get('cacheRead', 0)} "
                f"cache-write={usage.get('cacheWrite', 0)}; tool-results={_tool_result_count}; retries={_retry_count}"
                + (f"; {str(message.get('errorMessage'))[:90]}" if message.get("errorMessage") else "")
            )
    elif kind == "auto_retry_start":
        _retry_count += 1
        note = f"provider retry {event.get('attempt')}/{event.get('maxAttempts')}: {event.get('errorMessage', '')}"
    elif kind == "agent_settled":
        note = "Pi agent settled"
    if _LIVE is not None:
        _LIVE.event(event)
    if note:
        line = f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] {note}"
        if _LIVE is None or not _LIVE.line(line):
            print(line, flush=True)


@contextlib.contextmanager
def live_view(args, directory: Path, health: dict | None):
    """Show the live view while Pi runs; always gives the terminal back before the summary is printed."""
    global _LIVE, _SETUP, _LIVE_STREAMS
    setup, _SETUP = _SETUP, None
    lines = setup.restore() if setup else []
    if _LEAN["socket"] is None:
        lean = "no session"
    elif health is None:
        lean = "session leased; no gate"
    else:
        lean = f"session leased; gate {health['verdict']}, timeout {os.environ.get(lean_health.TIMEOUT_ENV, '?')}"
    _LIVE = live.start_run(
        args.run_id,
        directory,
        plain=args.plain,
        theorem=args.theorem,
        model=args.model,
        limit_usd=args.limit_usd,
        lean=lean,
        clear=bool(lines),
    )
    saved = (sys.stdout, sys.stderr)
    for line in lines:
        if _LIVE is None or not _LIVE.line(line):
            print(line, flush=True)
    if _LIVE is not None:
        _LIVE_STREAMS = saved
        sys.stdout, sys.stderr = _LiveSink(saved[0]), _LiveSink(saved[1])
    try:
        yield
    finally:
        sys.stdout, sys.stderr = saved
        _LIVE_STREAMS = None
        display, _LIVE = _LIVE, None
        if display is not None:
            display.stop()


_LEAN: dict = {"socket": None, "run_id": None, "directory": None}


def reference_failure_message(directory: Path) -> str:
    marker = lean_health.tripped(directory) or {}
    return (
        f"Lean unhealthy on {marker.get('version', 'unknown')}: "
        f"{marker.get('detail') or 'reference check failed'}; stopping before further spend"
    )


def raise_limit(directory: Path, old: float, new: float) -> None:
    """A resume may continue a run under a higher limit (still at most spend_limit_usd); run-config.json keeps the
    new limit and a record of each raise."""
    path = directory / "run-config.json"
    data = json.loads(path.read_text())
    data["limit_usd"] = new
    data.setdefault("limit_raises", []).append({"from": old, "to": new, "ts": time.time()})
    path.write_text(json.dumps(data, indent=2) + "\n")
    run_control.record_limit_raise(directory, old, new)


def run_models(args, directory: Path) -> list[tuple[str, str]]:
    """(role, model) for each model the run calls: the orchestrator and the worker, from the profile (a resume under
    the same profile keeps the models run-config recorded)."""
    if args.resume_run:
        recorded = open_run(directory)
        if recorded.profile == args.profile:
            return [("orchestrator", recorded.model), ("worker", recorded.worker_model)]
    return list(zip(model_config.PROFILE_ROLES, model_config.profile_models(args.profile, CONFIG), strict=True))


def switch_profile(directory: Path, old: str, new: str, orchestrator: str, worker: str) -> None:
    """A resume may continue a run under another profile; run-config.json keeps the new models and a record of
    each switch. The run's session and graph carry over; later calls are priced by the new models."""
    path = directory / "run-config.json"
    data = json.loads(path.read_text())
    data.update(
        profile=new, model=orchestrator, worker_model=worker,
        worker_thinking=CONFIG["models"][worker]["worker_thinking"],
    )
    data.setdefault("profile_switches", []).append({"from": old, "to": new, "ts": time.time()})
    path.write_text(json.dumps(data, indent=2) + "\n")


def start_lean_session(directory: Path, row: dict, run_id: str) -> str | None:
    """Lease this run's measurement project on the shared Lean service; returns the failure reason, or None when leased."""
    try:
        from arena import engine

        _LEAN["directory"] = directory
        path = lean_session.ensure_service()
        os.environ[lean_session.ENV] = path
        primary = engine.lease_projects(row)
        others = engine.lease_others(row)
        reply = lean_session.request(
            {
                "op": "lease",
                "protocol": lean_session.PROTOCOL,
                "run_id": run_id,
                "pid": os.getpid(),
                "primary": primary,
                **({"others": others} if others else {}),
            },
            5,
            path,
        )
        if not reply or not reply.get("ok"):
            raise lean_session.SessionError((reply or {}).get("reason", "service refused lease"))
        _LEAN.update(socket=path, run_id=run_id)
        os.environ[lean_session.RUN_ID_ENV] = run_id
        status = lean_session.request({"op": "status", "protocol": lean_session.PROTOCOL}, 5, path) or {}
        print(f"Lean session pid={status.get('pid')}; socket={path}", flush=True)
        return None
    except (lean_session.SessionError, OSError) as error:
        os.environ.pop(lean_session.ENV, None)
        print(f"Lean session unavailable ({error}); not starting the model", file=sys.stderr, flush=True)
        return f"Lean session unavailable ({error})"


def lean_gate(theorem: str, directory: Path, gate_fn=None) -> dict | None:
    """Blocking Lean health gate, run after the session daemon is up and before Pi or any model request.

    Healthy: the row's per-check limit goes into ARENA_LEAN_TIMEOUT (Pi and every tool process it spawns inherit the
    environment this runner copies for them). Returns the gate report, or None when no gate applies (no session, or
    ARENA_LEAN_GATE=0 for offline tests).
    """
    (directory / lean_health.TRIPPED_FILE).unlink(missing_ok=True)  # a resumed run starts with a clean breaker
    if _LEAN["socket"] is None or os.environ.get(lean_health.GATE_ENV) == "0":
        return None
    slots = lean_session.PRIMARY_MIN_WORKERS
    print(
        f"Lean health gate: warming {slots} workers and checking the reference proof on the measurement toolchain"
        + ("; warming the other toolchains" if engine.all_toolchains() else ""),
        flush=True,
    )
    report = (gate_fn or lean_health.gate)(theorem, slots, directory)
    if report["verdict"] == "healthy":
        lean_health.apply_timeout_env(report)
        print(f"Lean gate healthy: {lean_health.TIMEOUT_ENV}={os.environ[lean_health.TIMEOUT_ENV]}", flush=True)
    return report


def stop_unhealthy(args, directory: Path, reasons: list[str]) -> int:
    """End a run that never reached Pi (or was stopped by the breaker) as `lean_unhealthy`: cost.json and a
    result.json the normal tooling reads, exit status EXIT_CODE so a campaign skips the row and goes on."""
    print(f"Lean unhealthy; not starting the model: {'; '.join(reasons)}", file=sys.stderr, flush=True)
    try:
        run_control.read_state(directory)  # refreshes cost.json from control.jsonl
        print(render_lines(write_result(directory, lean_health.STOP_REASON)), end="", flush=True)
    except Exception as error:  # the stop must still be reported
        print(f"Run result failed: {error}", file=sys.stderr)
    print(f"stop_reason={lean_health.STOP_REASON}; spent $0 on the model", flush=True)
    return lean_health.EXIT_CODE


def stop_lean_session() -> None:
    """Release this run's lease (the service keeps its toolchains warm for a while); runs on every way out of `main`."""
    directory, _LEAN["directory"] = _LEAN["directory"], None
    path, _LEAN["socket"] = _LEAN["socket"], None
    run_id, _LEAN["run_id"] = _LEAN["run_id"], None
    os.environ.pop(lean_session.ENV, None)
    os.environ.pop(lean_session.RUN_ID_ENV, None)
    if directory is None:
        return
    if path and run_id:
        lean_session.request({"op": "release", "protocol": lean_session.PROTOCOL, "run_id": run_id}, 10, path)
    # A run that never got as far as `init` leaves nothing but the session's own files.
    try:
        if directory.is_dir() and all(
            item.name in lean_session.SESSION_FILES or item.name == "lean-session.log" for item in directory.iterdir()
        ):
            shutil.rmtree(directory)
    except OSError:
        pass


def code_mode_packet(mode: str) -> str:
    """Sol's `run` guidance in a run with --code-mode sol or all."""
    intro = text.render("packet/code-mode.sol_and_workers" if mode == "all" else "packet/code-mode.sol")
    return "\n" + intro + "\n" + text.render("packet/code-mode.ideas") + "\n"


def run_prompt(args) -> tuple[str, str]:
    """(the prompt Pi gets, the certified packet inside it); the recorded hash covers the packet alone, as campaigns compare."""
    if args.preflight:
        prompt = text.render("messages/run.preflight")
        return prompt, prompt
    certified = packet(args.theorem, args.model, worker=args.worker_model)
    extras = ("\n" + text.render("packet/cards-team") + "\n" if args.cards else "") + (
        code_mode_packet(args.code_mode) if args.code_mode in ("sol", "all") else ""
    )
    return certified + extras, certified


def _extension_file(path: Path) -> Path:
    """A `--pi-extension` directory loads through its index.ts."""
    path = path.resolve()
    return path / "index.ts" if path.is_dir() else path


@dataclass(frozen=True, kw_only=True)
class RunSettings:
    """Options `arena run` and `arena campaign` share (a campaign forwards them to every run)."""

    thinking: str = CONFIG["thinking"]["default"]
    # Strategy cards: the `patterns` tool for every actor and cards in each worker's first packet. Off by default.
    cards: Annotated[bool, Parameter(negative="")] = False
    # Code mode: the `run` tool (a JavaScript snippet that calls the Lean tools) for sol, workers, or all. Off by default.
    code_mode: str = "off"
    # Compile every best on every provisioned toolchain during the run (more RAM and CPU). Off: the run compiles the
    # measurement version only and `arena submit` checks the rest.
    all_toolchains: Annotated[bool, Parameter(negative="")] = False
    # Extra Pi extensions (repeatable), loaded after arena.ts: an addon's tracing hook, for one. None loads nothing.
    pi_extension: list[Path] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class RunOptions(RunSettings):
    profile: Literal[PROFILES]  # models.yaml `profiles`: the run's orchestrator and worker models
    theorem: str
    run_id: str
    agent_dir: Path  # the source Pi agent dir (auth.json, settings, plugins); each run seeds its own copy from it
    limit_usd: float = CONFIG["spend_limit_usd"]
    no_lean_session: Annotated[bool, Parameter(negative="")] = False
    preflight: bool = False
    test_extension: list[Path] = field(default_factory=list)
    resume_run: bool = False
    dry_run: bool = False
    plain: bool = False


def execute(options: RunOptions) -> int:
    campaign.RUNTIME_SINK = _phase_sink
    try:
        return run(options)
    except KeyboardInterrupt:
        # Ctrl+C before Pi started (packet, Lean gate): from Pi's start on, `interrupt` handles it and never raises.
        print("interrupted before Pi started; no model spend", file=sys.stderr, flush=True)
        return 130
    finally:
        campaign.RUNTIME_SINK = None
        global _SETUP
        setup, _SETUP = _SETUP, None
        if setup is not None:
            for line in setup.restore():
                print(line, flush=True)
        stop_lean_session()


def run(options: RunOptions) -> int:
    global _request_count, _tool_result_count, _retry_count
    _tool_started.clear()
    _request_count = _tool_result_count = _retry_count = 0
    args = SimpleNamespace(**asdict(options))
    if args.profile not in PROFILES:
        print(f"error: unknown profile {args.profile!r}; choose from {', '.join(PROFILES)}", file=sys.stderr)
        return 2
    if args.thinking not in THINKING_LEVELS:
        print(
            f"error: unknown thinking level {args.thinking!r}; choose from {', '.join(THINKING_LEVELS)}",
            file=sys.stderr,
        )
        return 2

    if not math.isfinite(args.limit_usd) or not 0 < args.limit_usd <= CONFIG["spend_limit_usd"]:
        print(f"error: --limit-usd must be above 0 and at most {CONFIG['spend_limit_usd']:g}", file=sys.stderr)
        return 2

    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", args.run_id):
        print("error: --run-id must be a Pi-compatible session ID", file=sys.stderr)
        return 2
    rows = [json.loads(line) for line in engine.benchmark_path().read_text().splitlines()]
    row = next((row for row in rows if row["name"] == args.theorem), None)
    if row is None:
        print(f"error: unknown warm-up theorem: {args.theorem}", file=sys.stderr)
        return 2

    if args.code_mode not in CODE_MODES:
        print(f"error: unknown code mode {args.code_mode!r}; choose from {', '.join(CODE_MODES)}", file=sys.stderr)
        return 2
    if not Path(args.agent_dir).is_dir():
        print(f"error: --agent-dir {args.agent_dir} is not a directory", file=sys.stderr)
        return 2
    directory = run_dir(args.run_id)
    if directory.exists() != args.resume_run:
        print("error: --resume-run must be used exactly when the run ID already exists", file=sys.stderr)
        return 2
    if args.resume_run:
        try:
            open_run(directory)
        except RunSchemaError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    models = run_models(args, directory)
    args.model, args.worker_model = (name for _role, name in models)
    if args.resume_run:
        args.all_toolchains = open_run(directory).all_toolchains  # a resume keeps what the run started with
    if args.all_toolchains:
        os.environ[engine.ALL_TOOLCHAINS_ENV] = "1"
    else:
        os.environ.pop(engine.ALL_TOOLCHAINS_ENV, None)
    global _SETUP
    if not args.dry_run and live.enabled(args.plain):
        _SETUP = _Setup(args.run_id)
    lease_error = None
    if not args.dry_run and not args.no_lean_session:
        lease_error = start_lean_session(directory, row, args.run_id)
    if args.resume_run:
        config = open_run(directory)
        if config.theorem != args.theorem:
            print("error: resume theorem differs from the original run", file=sys.stderr)
            return 2
        if not args.dry_run:
            repairs = resume_repair.fix_limit(directory, args.limit_usd) + resume_repair.fix_skill_hash(directory)
            if repairs:
                print(f"resume repairs: {resume_repair.describe(repairs)}")
                config = open_run(directory)
        args.limit_usd = max(args.limit_usd, config.limit_usd)
        if config.thinking:
            args.thinking = config.thinking
        if args.limit_usd > config.limit_usd and not args.dry_run:
            raise_limit(directory, config.limit_usd, args.limit_usd)
        if not args.dry_run:
            run_control.record_resume(directory)
        if config.profile != args.profile and not args.dry_run:
            switch_profile(directory, config.profile, args.profile, args.model, args.worker_model)
        if args.cards and not config.cards:
            print("error: resume cards setting differs from the original run", file=sys.stderr)
            return 2
        args.cards = config.cards
        args.code_mode = config.code_mode
        prompt = text.render("messages/run.resume")
    else:
        prompt, certified = run_prompt(args)
    missing = [path for path in args.pi_extension if not _extension_file(path).is_file()]
    if missing:
        print(f"error: --pi-extension path not found: {', '.join(map(str, missing))}", file=sys.stderr)
        return 2
    command = [
        "pi",
        "--offline",
        "--approve",
        "--mode",
        "json",
        "--no-builtin-tools",
        "--no-context-files",
        "--no-extensions",
        "--no-skills",
        "--no-prompt-templates",
        *[item for path in args.test_extension for item in ("--extension", str(path.resolve()))],
        "--extension",
        str(ROOT / "packages/arena-pi/extensions/arena.ts"),
        *[item for path in args.pi_extension for item in ("--extension", str(_extension_file(path)))],
        "--system-prompt",
        SYSTEM_PROMPT,
        "--append-system-prompt",
        skill_prompt(),
        "--thinking",
        args.thinking,
        "--model",
        model_config.pi_model(args.model, CONFIG),
        "--session-id",
        args.run_id,
        "--session-dir",
        str(directory / "session"),
        "--name",
        f"{args.theorem} | {args.model} | {args.run_id}",
        "--",
        f"/arena {args.theorem}",
        prompt,
    ]
    if args.dry_run:
        print(f"Validated {args.theorem} with {args.model}; session {args.run_id}; limit ${args.limit_usd:g}")
        print("Pi will write packet, candidate ledger, events, cost, and session under", directory)
        return 0
    price_problems = [] if args.test_extension else model_config.catalog_price_problems(CONFIG)
    if price_problems:
        print("Pi's catalog prices differ from models.yaml; the spend stop would be wrong:", file=sys.stderr)
        print("\n".join(price_problems), file=sys.stderr)
        return 1
    # This process files the baseline and launches Pi as the orchestrator: "sol" internally whatever model it runs.
    # Workers get their own identity from pi_rpc.
    os.environ.update({"ARENA_ACTOR_ID": "sol", "ARENA_SESSION_ID": args.run_id})
    if not args.resume_run:
        init(
            args.theorem,
            args.run_id,
            {
                "theorem": args.theorem,
                "agent_dir": str(args.agent_dir),
                "profile": args.profile,
                "model": args.model,
                "pi_model": model_config.pi_model(args.model, CONFIG),
                "limit_usd": args.limit_usd,
                "packet_sha256": hashlib.sha256(certified.encode()).hexdigest(),
                "thinking": args.thinking,
                "worker_model": args.worker_model,
                "worker_thinking": CONFIG["models"][args.worker_model]["worker_thinking"],
                **({"cards": True} if args.cards else {}),
                **({"code_mode": args.code_mode} if args.code_mode != "off" else {}),
                **({"all_toolchains": True} if args.all_toolchains else {}),
                "skill": {"name": "arena-lean", "sha256": skill_hash()},
                "code": code_version(),
            },
            model=args.model,
            worker=args.worker_model,
        )
    if lease_error is not None:
        return stop_unhealthy(args, directory, [lease_error])
    health = lean_gate(args.theorem, directory)
    if health is not None and health["verdict"] != "healthy":
        return stop_unhealthy(args, directory, health["reasons"])
    shadow = directory / "scratch" / "project"
    env = os.environ.copy()
    env["ARENA_BUDGET_REQUIRED"] = "1"
    env["ARENA_AUTOCONTINUE"] = "0" if args.preflight else "1"
    env["ARENA_RUN_ID"] = args.run_id
    env["ARENA_BENCHMARK"] = str(engine.benchmark_path())  # `/arena <theorem>` looks the row up here
    if args.cards:
        env["ARENA_CARDS"] = "1"
    if args.code_mode in ("sol", "all"):
        env["ARENA_CODE_MODE"] = "1"
    env["ARENA_MODEL"] = args.model
    env["ARENA_PI_MODEL_ID"] = CONFIG["models"][args.model].get("id", args.model)
    env["ARENA_MODELS_JSON"] = model_config.pi_json(CONFIG)
    env["ARENA_LIMIT_USD"] = str(args.limit_usd)
    env["ARENA_REQUEST_OUTPUT_TOKENS"] = str(CONFIG["models"][args.model]["request_output_tokens"])
    env["ARENA_OUTAGE_LIMIT_MS"] = str(CONFIG["outage_limit_ms"])
    env["ARENA_STREAM_IDLE_S"] = str(CONFIG["stream_idle_s"])
    env["ARENA_RETRY_BASE_MS"] = str(CONFIG["retry"]["base_delay_ms"])
    env["ARENA_BUDGET_REPORT_PATH"] = str(directory / "cost.json")
    print(
        f"Pi session={args.run_id}; model={args.model}; limit=${args.limit_usd:g}; resume={args.resume_run}",
        flush=True,
    )
    # Pi reads the project's .pi/settings.json. Compaction is the only thing allowed to rewrite
    # history, and only once the context passes the model's compaction.at_tokens.
    (shadow / ".pi").mkdir(exist_ok=True)
    (shadow / ".pi" / "settings.json").write_text(json.dumps(pi_settings(args, CONFIG), indent=2) + "\n")
    # Pi reads models.json only from its agent directory, so the run gets its own directory that links
    # everything else (auth.json, plugins, settings) from the operator's and caps the run model's maxTokens.
    selected_model = CONFIG["models"][args.model]
    env["PI_CODING_AGENT_DIR"] = str(
        seed_agent_dir(
            directory / "pi-agent",
            Path(args.agent_dir),
            model_config.provider(args.model, CONFIG),
            selected_model.get("id", args.model),
            selected_model["request_output_tokens"],
        )
    )
    refresh_login(model_config.provider(args.model, CONFIG), env)
    event_log = directory / "events.jsonl"
    event_offset = event_log.stat().st_size if event_log.exists() else 0
    state: dict = {"process": None, "signal": None, "timer": None, "tripped": False}
    stop_lock = threading.Lock()
    segment_started = time.time()

    def force_stop() -> None:
        process = state["process"]
        if process is not None and process.poll() is None:
            print("Pi did not stop in time; killing it", file=sys.stderr, flush=True)
            kill_group(process, signal.SIGKILL)

    def interrupt(signum, _frame):
        # Pi runs in its own session, so a terminal Ctrl+C reaches only this
        # runner. Pi's JSON mode shuts down cleanly (and writes cost.json) on
        # SIGTERM but not on SIGINT, so every stop request becomes a SIGTERM.
        if state["signal"] is not None:
            force_stop()
            return
        state["signal"] = signum
        process = state["process"]
        if process is not None and process.poll() is None:
            print(
                f"Stopping Pi cleanly (up to {STOP_GRACE_S}s); press Ctrl+C again to kill it",
                file=sys.stderr,
                flush=True,
            )
            process.terminate()
            state["timer"] = threading.Timer(STOP_GRACE_S, force_stop)
            state["timer"].daemon = True
            state["timer"].start()

    def stop_pi(message: str) -> None:
        with stop_lock:
            if state["tripped"]:
                return
            state["tripped"] = True
        print(message, file=sys.stderr, flush=True)
        process = state["process"]
        if process is not None and process.poll() is None:
            process.terminate()
            state["timer"] = threading.Timer(STOP_GRACE_S, force_stop)
            state["timer"].daemon = True
            state["timer"].start()

    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, interrupt)
    with (
        Coordinator(directory) as coordinator,
        event_log.open("a") as output,
        live_view(args, directory, health),
    ):
        env["ARENA_GENERATION"] = coordinator.generation
        if args.resume_run:
            command[-1] = resume_prompt(directory)  # the coordinator has relaunched the earlier jobs by now
        model_phase_id = f"model:{os.getpid()}:{time.monotonic_ns()}"
        process = subprocess.Popen(
            command,
            cwd=shadow,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            start_new_session=True,
        )
        _runtime_event(directory, {"kind": "phase", "phase": "model", "phase_id": model_phase_id, "status": "start"})
        state["process"] = process
        assert process.stderr is not None
        stderr_reader = threading.Thread(
            target=drain_pi_stderr, args=(process.stderr, directory / "pi-stderr.log"), daemon=True
        )
        stderr_reader.start()
        if state["signal"] is not None:
            process.terminate()
        assert process.stdout is not None
        for line in process.stdout:
            line = stamp_tool_event(line)
            output.write(line)
            output.flush()
            try:
                log_event(json.loads(line))
            except (json.JSONDecodeError, TypeError, ValueError):
                print(f"[{datetime.now().astimezone().strftime('%H:%M:%S')}] non-JSON Pi output recorded", flush=True)
            if not state["tripped"] and lean_health.tripped(directory):
                marker = lean_health.tripped(directory) or {}
                if marker.get("source") == "reference_check":
                    message = reference_failure_message(directory)
                else:
                    message = (
                        f"Lean circuit breaker tripped ({lean_health.BREAKER_LIMIT} consecutive Lean timeouts or "
                        "failures); stopping Pi cleanly"
                    )
                stop_pi(message)
        try:
            exit_code = process.wait(timeout=STOP_GRACE_S)
        except subprocess.TimeoutExpired:
            kill_group(process, signal.SIGKILL)
            exit_code = process.wait()
        stderr_reader.join(timeout=5)
        # Every stop path leaves one durable run_stop row, and the stop ends the jobs still open (the budget stop
        # wrote its own row already).
        stop_reason = (
            lean_health.STOP_REASON if state["tripped"] or lean_health.tripped(directory)
            else "operator_stop" if state["signal"] is not None
            else None
        )
        if stop_reason is not None:
            run_control.stop_run(directory, stop_reason)
        if run_control.stopped(directory):
            if stop_reason is None:
                # The spend stop only forbids new model requests: tools already running (compiles) finish and are
                # recorded before the helpers are ended and the closing drain reads the ledger.
                run_control.wait_tools_in_flight(directory, lean_health.LIMIT_CAP + STOP_GRACE_S)
            orchestration.end_open_jobs(directory)
    _runtime_event(
        directory,
        {"kind": "phase", "phase": "model", "phase_id": model_phase_id, "status": "end", "exit_code": exit_code},
    )
    if state["timer"] is not None:
        state["timer"].cancel()
    # Lean servers and evaluations Pi started share its process group.
    kill_group(process, signal.SIGTERM)
    return finish(
        args,
        directory,
        event_log,
        event_offset,
        exit_code,
        state["signal"],
        segment_started,
        tripped=state["tripped"] or lean_health.tripped(directory) is not None,
    )


def resume_prompt(directory: Path) -> str:
    """The orchestrator's resume message: the plain continuation line, then each earlier job's role, state and best."""
    roster = orchestration.resume_roster(directory)
    head = text.render("messages/run.resume")
    if not roster:
        return head
    return "\n".join([head, text.render("messages/run.resume_roster_head"), *roster,
                      text.render("messages/run.resume_roster_tail")])


def stamp_tool_event(line: str) -> str:
    """Add the wall-clock `ts` to tool_execution_start/end events so tool latency can be computed later."""
    if '"tool_execution_' not in line:
        return line
    try:
        event = json.loads(line)
    except ValueError:
        return line
    if event.get("type") in ("tool_execution_start", "tool_execution_end") and "ts" not in event:
        event["ts"] = round(time.time(), 3)
        return json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    return line


def _ledger_stop(directory: Path) -> str | None:
    """The stop the Pi extension recorded in its last cost-ledger control row, if any."""
    controls = []
    with contextlib.suppress(OSError, ValueError):
        controls = [
            row
            for row in map(json.loads, (directory / "cost-ledger.jsonl").read_text().splitlines())
            if row.get("kind") == "control"
        ]
    return controls[-1].get("stop") if controls else None


def _stopped_on_purpose(directory: Path) -> bool:
    """True when the cost ledger's last control row says the run ended by its spend limit."""
    return _ledger_stop(directory) == "limit_reached"


# Subscription logins (Codex) hand out access tokens that last about an hour. Inside a run, Pi's own
# refresh of an expired token is aborted before the request goes out, so the run starts with a fresh one.
LOGIN_MIN_EXPIRY = "55m"


def refresh_login(provider: str, env: dict) -> None:
    """Refresh an OAuth login that has less than LOGIN_MIN_EXPIRY left. API-key providers are a no-op."""
    try:
        done = subprocess.run(
            ["pi", "auth", "print-bearer-token", "--provider", provider, "--min-expiry", LOGIN_MIN_EXPIRY],
            env=env,
            stdout=subprocess.DEVNULL,  # the token itself is never read or logged
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"login refresh for {provider} did not run: {error}", file=sys.stderr, flush=True)
        return
    if done.returncode != 0:
        detail = " ".join(line for line in done.stderr.splitlines() if not line.startswith("Warning"))[:200]
        print(f"login refresh for {provider} failed (exit {done.returncode}): {detail}", file=sys.stderr, flush=True)


def kill_group(process: subprocess.Popen, number: int) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, number)


def _until_stopped(job, skipped: str):
    """Run `job()`; a further stop request skips what is left of it (None)."""

    def skip(_signum, _frame):
        raise KeyboardInterrupt

    previous = {}
    if threading.current_thread() is threading.main_thread():
        previous = {number: signal.signal(number, skip) for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        return job()
    except KeyboardInterrupt:
        print(skipped, file=sys.stderr, flush=True)
        return None
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def closing_drain(theorem: str, run_id: str) -> dict | None:
    """Full-check queued candidates for up to DRAIN_S; a further stop request skips the rest (None)."""
    return _until_stopped(
        lambda: autocheck(theorem, run_id, DRAIN_S, closing=True), "Closing checks skipped by a further stop request"
    )


def finish(
    args,
    directory: Path,
    event_log: Path,
    event_offset: int,
    exit_code: int,
    interrupted: int | None,
    segment_started: float = 0.0,
    tripped: bool = False,
) -> int:
    """Always leave cost.json and result.json behind, even for a killed or crashed run."""
    report_path = directory / "cost.json"
    from arena.run_control import read_state

    read_state(directory)  # refreshes cost.json from control.jsonl
    summary_phase_ended = False
    try:
        # Checks still queued when the model stopped are finished here (no model cost), on a normal end
        # and on an operator stop alike, so the submission reflects every candidate the model produced.
        # Only an unhealthy Lean skips them.
        drained = closing_drain(args.theorem, args.run_id) if not tripped else None
        if drained and (drained["checked"] or drained.get("remaining") or drained.get("skipped")):
            print(
                f"Background checks after Pi exited: {drained['checked']}; skipped (cannot beat the best) {drained.get('skipped', [])}; still pending {drained.get('remaining', [])}{' (drain cap reached)' if drained.get('timed_out') else ''}",
                flush=True,
            )
        summary_phase_id = f"summary:{os.getpid()}:{time.monotonic_ns()}"
        _runtime_event(
            directory, {"kind": "phase", "phase": "summary", "phase_id": summary_phase_id, "status": "start"}
        )
        if not tripped:
            final_toolchain_check(args.theorem, args.run_id)  # the reported best passed every listed toolchain
        submission(args.run_id)
        _runtime_event(directory, {"kind": "phase", "phase_id": summary_phase_id, "phase": "summary", "status": "end"})
        summary_phase_ended = True
    except Exception as error:
        if "summary_phase_id" in locals() and not summary_phase_ended:
            _runtime_event(
                directory,
                {
                    "kind": "phase",
                    "phase": "summary",
                    "phase_id": summary_phase_id,
                    "status": "error",
                    "error": str(error)[:300],
                },
            )
        print(f"Choosing the submission failed: {error}", file=sys.stderr)
    ledger_stop = _ledger_stop(directory)  # usage_limit, provider_unreachable, error_loop: result.json names them
    try:
        written = write_result(
            directory,
            "interrupted" if interrupted is not None and not tripped
            else lean_health.STOP_REASON if tripped
            else ledger_stop if ledger_stop not in (None, "limit_reached") else None,
        )
        if live.enabled(args.plain):
            live.print_result(written)
        else:
            print(render_lines(written), end="", flush=True)
    except Exception as error:  # a result failure must never hide the run's own outcome
        print(f"Run result failed: {error}", file=sys.stderr)
    if tripped:
        print(f"stop_reason={lean_health.STOP_REASON}; cost.json and result.json were written", flush=True)
        return lean_health.EXIT_CODE
    if interrupted is not None:
        print(f"Interrupted by signal {interrupted}; cost.json and result.json were written", file=sys.stderr)
        return 128 + interrupted
    print(f"Pi exit={exit_code}; events={directory / 'events.jsonl'}; cost={report_path}")
    if exit_code:
        return exit_code
    if not report_path.exists():
        print("Pi did not produce a cost report", file=sys.stderr)
        return 1
    report = json.loads(report_path.read_text())
    if report.get("error") or report.get("theorem") != args.theorem:
        print(f"Invalid cost report: {report.get('error', 'theorem mismatch')}", file=sys.stderr)
        return 1
    if Decimal(str(report.get("limit_usd") or 0)) != run_threshold(directory):
        print("Arena limit configuration changed", file=sys.stderr)
        return 1
    spent_usd = float(report["spent_usd"])
    cache = report.get("cache_utilization", {})
    if cache.get("all", {}).get("reuse_pct") is not None:
        print(
            f"Cache hit rate: all={cache['all']['reuse_pct']:.1f}% recent-10={cache['recent_ten']['reuse_pct']:.1f}%",
            flush=True,
        )
    if spent_usd > args.limit_usd:
        print(
            f"Spend overshot the ${args.limit_usd:g} limit by ${spent_usd - args.limit_usd:.6f} on the last call",
            file=sys.stderr,
        )
    if attempt_has_model_error(event_log, event_offset, _stopped_on_purpose(directory)):
        print("Pi ended with a model error or abort; inspect events.jsonl", file=sys.stderr)
        return 1
    return 0
