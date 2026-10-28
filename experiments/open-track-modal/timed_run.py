"""Run `arena run` for a fixed amount of theorem work, then stop it cleanly.

  uv run python experiments/open-track-modal/timed_run.py --work-seconds 600 -- <arena run args, incl. --run-id ID>

The clock starts at the run's first model request (the first `request` row of runs/pi-budget/<id>/trace-journal.jsonl),
not at launch, so setup and cold starts are not counted. After the work time it sends SIGINT to the child (arena run
turns a signal into a clean `operator_stop`), waits 180 s, then SIGTERM, then SIGKILL, signalling the child's process
group only. Output is teed to runs/pi-budget/<id>.console.log; timing goes to runs/pi-budget/<id>/timed_run.json.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRACE_S = 180
FIRST_REQUEST_TIMEOUT_S = 60 * 60  # a run that never sends a request is stopped, not waited on forever


def run_id_of(args: list[str]) -> str:
    for i, arg in enumerate(args):
        if arg == "--run-id" and i + 1 < len(args):
            return args[i + 1]
        if arg.startswith("--run-id="):
            return arg.split("=", 1)[1]
    sys.exit("error: pass --run-id <id> after --")


def first_request_ts(journal: Path) -> float | None:
    """Epoch seconds of the first `request` row, or None while there is none."""
    try:
        with journal.open() as rows:
            for line in rows:
                if '"kind":"request"' in line.replace(" ", ""):
                    return json.loads(line)["ts"] / 1000
    except (OSError, ValueError, KeyError):
        pass
    return None


def arena_command() -> list[str]:
    """The venv's arena script, so the signal reaches arena itself and not a `uv run` wrapper."""
    script = ROOT / ".venv" / "bin" / "arena"
    return [str(script)] if script.exists() else ["uv", "run", "arena"]


def signal_group(pgid: int, number: int) -> None:
    try:
        os.killpg(pgid, number)
    except (ProcessLookupError, PermissionError):
        pass


def signal_pid(pid: int, number: int) -> None:
    """SIGINT goes to the arena run process itself (its handler stops Pi); the escalations take its whole group."""
    try:
        os.kill(pid, number)
    except ProcessLookupError:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work-seconds", type=float, required=True)
    parser.add_argument("arena_args", nargs=argparse.REMAINDER)
    options = parser.parse_args()
    args = options.arena_args[1:] if options.arena_args[:1] == ["--"] else options.arena_args
    run_id = run_id_of(args)
    base = ROOT / "runs" / "pi-budget"
    directory, console = base / run_id, base / f"{run_id}.console.log"
    base.mkdir(parents=True, exist_ok=True)

    launched = time.time()
    log = console.open("ab")
    child = subprocess.Popen(
        [*arena_command(), "run", *args], cwd=ROOT, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
    )

    def tee() -> None:
        assert child.stdout is not None
        for chunk in iter(lambda: child.stdout.readline(), b""):
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            log.write(chunk)
            log.flush()

    pump = threading.Thread(target=tee, daemon=True)
    pump.start()
    print(f"[timed_run] launched pid={child.pid} run={run_id}; work {options.work_seconds:g}s from the first request", flush=True)

    first = None
    while child.poll() is None and first is None and time.time() - launched < FIRST_REQUEST_TIMEOUT_S:
        first = first_request_ts(directory / "trace-journal.jsonl")
        time.sleep(0.5)
    stop_sent = None
    if child.poll() is None:
        if first is not None:
            print(f"[timed_run] first request at {time.strftime('%H:%M:%S', time.localtime(first))}", flush=True)
        deadline = (first or time.time()) + options.work_seconds
        while child.poll() is None and time.time() < deadline:
            time.sleep(0.5)
        if child.poll() is None:
            stop_sent = time.time()
            print("[timed_run] work time over: SIGINT (clean operator stop)", flush=True)
            for number in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                signal_pid(child.pid, number) if number == signal.SIGINT else signal_group(child.pid, number)
                try:
                    child.wait(timeout=GRACE_S if number != signal.SIGKILL else 30)
                    break
                except subprocess.TimeoutExpired:
                    print(f"[timed_run] still running after {GRACE_S}s; escalating", flush=True)
    code = child.wait()
    pump.join(timeout=10)
    log.close()
    exited = time.time()
    report = {
        "run_id": run_id, "launched_at": launched, "first_request_at": first,
        "setup_s": None if first is None else round(first - launched, 1),
        "stop_sent_at": stop_sent, "exited_at": exited,
        "work_s": None if first is None else round((stop_sent or exited) - first, 1),
        "stop_to_exit_s": None if stop_sent is None else round(exited - stop_sent, 1),
        "exit_code": code, "work_seconds_requested": options.work_seconds,
    }
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "timed_run.json").write_text(json.dumps(report, indent=2) + "\n")
    print("[timed_run] " + json.dumps(report), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
