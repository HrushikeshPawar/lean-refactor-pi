#!/usr/bin/env python3
"""Provision the Lean workspaces a benchmark row needs, one per pinned (version, commit).

For each version the row lists: a shared clone `workspaces/<source>-repo` gets a detached worktree
`workspaces/<source>-<version>` at the pinned commit, Mathlib's prebuilt cache is fetched, and the
row's own module is built so its imports have object files. Standalone rows (no file in a
repository, e.g. PutnamBench) pin Mathlib itself; their header only imports Mathlib, so the cache
is all they need. The environment registry finds the worktrees by their git HEAD.

    python arena provision --row "Cslib.CCS.bisimilarity_congr_choice"
    python arena provision --row putnam_1964_b2 --dry-run
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from arena import engine, scheduler
from arena.engine import ROOT, RUNS_ROOT

WORKSPACES = ROOT / "workspaces"
LOGS = RUNS_ROOT / "provision"
# Provisioning locks against itself here; a campaign holds the campaign lock and only runs rows whose
# index exists, so the two can share the machine. Provisioning still never starts under a campaign.
PROVISION_LOCK = RUNS_ROOT / "provision.lock"
MATHLIB = "https://github.com/leanprover-community/mathlib4"


def row_for(name: str) -> dict:
    for line in engine.benchmark_path().read_text().splitlines():
        row = json.loads(line)
        if row["name"] == name:
            return row
    raise SystemExit(f"Unknown benchmark row: {name}")


def plan(row: dict) -> list[dict]:
    """One step list per pinned version; the URL falls back to Mathlib for standalone rows."""
    url = row.get("url") or MATHLIB
    repo = WORKSPACES / f"{row['source']}-repo"
    module = row["file_path"][: -len(".lean")].replace("/", ".") if row.get("file_path") else None
    steps = []
    for pair in row["version_info"]:
        for version, commit in pair.items():
            steps.append(
                {
                    "version": version,
                    "commit": commit,
                    "url": url,
                    "repo": repo,
                    "worktree": WORKSPACES / f"{row['source']}-{version}",
                    "module": module,
                }
            )
    return steps


def run(command: list[str], cwd: Path, log, timeout: int) -> None:
    log.write(f"\n$ {' '.join(command)}  (in {cwd})\n")
    log.flush()
    started = time.monotonic()
    done = subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
    log.write(f"[exit {done.returncode} after {time.monotonic() - started:.0f}s]\n")
    log.flush()
    if done.returncode:
        raise RuntimeError(f"{' '.join(command[:3])} failed with exit {done.returncode}; see {log.name}")


def head(path: Path) -> str | None:
    done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, text=True, capture_output=True)
    return done.stdout.strip() if done.returncode == 0 else None


def provision(step: dict, log, build_timeout: int, minimal_cache: bool = True, full_fallback: bool = False) -> None:
    repo, worktree, commit = step["repo"], step["worktree"], step["commit"]
    if not (repo / ".git").exists():
        run(["git", "clone", "--no-checkout", "--filter=blob:none", step["url"], str(repo)], WORKSPACES, log, 3600)
    if worktree.exists():
        if head(worktree) != commit:
            raise RuntimeError(f"{worktree} exists at another commit; move it aside first")
    else:
        run(["git", "fetch", "--quiet", "origin", commit], repo, log, 1800)
        run(["git", "worktree", "add", "--detach", str(worktree), commit], repo, log, 600)
    seed_mathlib(worktree, log)
    manifest = json.loads((worktree / "lake-manifest.json").read_text())
    if not any(p["name"] == "mathlib" for p in manifest["packages"]):  # e.g. Strata from v4.31: no Mathlib cache to fetch
        if step["module"]:
            run(["lake", "build", step["module"]], worktree, log, build_timeout)
        return
    # Mathlib's prebuilt cache saves hours of compilation. On a
    # metered link fetch only the files the target module imports (and their dependencies).
    wanted = mathlib_entry_files(worktree, step["module"]) if step["module"] and minimal_cache else []
    try:
        run(["lake", "exe", "cache", "get", *wanted], worktree, log, 3600)
    except RuntimeError:
        if not wanted or not full_fallback:
            raise
        log.write("[selective cache get failed; fetching the full cache]\n")
        run(["lake", "exe", "cache", "get"], worktree, log, 3600)
    if step["module"]:
        run(["lake", "build", step["module"]], worktree, log, build_timeout)


def mathlib_clone() -> Path | None:
    """A local Mathlib clone under workspaces/ (e.g. the PutnamBench repo), to seed packages from."""
    for repo in sorted(WORKSPACES.glob("*-repo")):
        done = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo, text=True, capture_output=True)
        if done.stdout.strip().rstrip("/").removesuffix(".git").endswith("leanprover-community/mathlib4"):
            return repo
    return None


def seed_mathlib(worktree: Path, log) -> None:
    """Give the workspace its Mathlib package as a worktree of the local clone at the pinned revision,
    so Lake does not download Mathlib's whole history. The worktree carries the manifest's exact URL,
    because Lake re-clones a package whose remote URL differs."""
    manifest = json.loads((worktree / "lake-manifest.json").read_text())
    package = next((p for p in manifest["packages"] if p["name"] == "mathlib"), None)
    target = worktree / ".lake" / "packages" / "mathlib"
    source = mathlib_clone()
    if package is None or source is None or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "fetch", "--quiet", "origin", package["rev"]], source, log, 1800)
    run(["git", "config", "extensions.worktreeConfig", "true"], source, log, 60)
    run(["git", "worktree", "add", "--detach", str(target), package["rev"]], source, log, 1800)
    run(["git", "config", "--worktree", "remote.origin.url", package["url"]], target, log, 60)


def mathlib_entry_files(worktree: Path, module: str) -> list[str]:
    """Mathlib modules the target module's local import closure imports directly."""
    pattern = re.compile(r"^\s*(?:public\s+|private\s+)?(?:meta\s+)?import\s+(?:all\s+)?([\w.«»]+)", re.M)
    local = module.split(".")[0]
    seen: set[str] = set()
    entries: set[str] = set()
    todo = [module]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        path = worktree / (name.replace(".", "/") + ".lean")
        if not path.exists():
            continue
        for imported in pattern.findall(path.read_text(errors="ignore")):
            if imported.split(".")[0] == local:
                todo.append(imported)
            elif imported.startswith("Mathlib"):
                # Module names, not file paths: the cache tool resolves paths from the
                # downstream project's root, where Mathlib's files do not exist.
                entries.add(imported)
    return sorted(entries)


# Stages in order, with the share of total time each usually takes.
STAGES = [
    ("clone", "git clone", 0.05),
    ("checkout", "git worktree add --detach", 0.05),
    ("seed Mathlib", "remote.origin.url", 0.05),
    ("Mathlib cache", "lake exe cache get", 0.35),
    ("build", "lake build", 0.50),
]
BAR = 16


def status(name: str) -> tuple[float, str, bool, bool]:
    """(fraction done, what is happening, finished, failed) for one environment."""
    log = LOGS / f"{name}.log"
    if not log.exists():
        return 0.0, "waiting to start", False, False
    text = log.read_text(errors="ignore")
    # Only the latest attempt counts; earlier, interrupted attempts stay in the log above it.
    text = text[text.rfind("=== provisioning") :] if "=== provisioning" in text else text
    commands = list(re.finditer(r"^\$ (.*)$", text, re.M))
    if not commands:
        return 0.0, "starting", False, False
    last = commands[-1]
    tail = text[last.end() :]
    stage_index = max((i for i, (_, marker, _) in enumerate(STAGES) if marker in last[1]), default=0)
    done_share = sum(share for _, _, share in STAGES[:stage_index])
    share = STAGES[stage_index][2]
    exit_code = re.search(r"\[exit (\d+) after (\d+)s\]", tail)
    if exit_code and exit_code[1] != "0":
        return done_share, f"FAILED at {STAGES[stage_index][0]} (see {log.name})", True, True
    if exit_code and STAGES[stage_index][0] == "build":
        return 1.0, f"done (build {exit_code[2]}s)", True, False
    inner, detail = 0.0, ""
    if STAGES[stage_index][0] == "build":
        steps = re.findall(r"\[(\d+)/(\d+)\]", tail)
        if steps:
            current, total = map(int, steps[-1])
            inner, detail = current / total, f" {current}/{total} modules"
    elif STAGES[stage_index][0] == "Mathlib cache":
        if "downloading https://releases.lean-lang.org" in tail and "installing" not in tail:
            detail = " (downloading Lean toolchain)"
        elif "cloning" in tail and "Built Cache" not in tail:
            detail = " (fetching small dependencies)"
        elif "Decompress" in tail or "unpack" in tail.lower():
            inner, detail = 0.8, " (unpacking)"
        else:
            inner, detail = 0.4, " (downloading cache files)"
    elif exit_code:
        inner = 1.0
    return done_share + share * inner, f"{STAGES[stage_index][0]}{detail}", False, False


def _built(step: dict) -> bool:
    worktree = step["worktree"]
    if step["module"]:
        return (worktree / ".lake/build/lib/lean" / (step["module"].replace(".", "/") + ".olean")).is_file()
    # A workspace that is Mathlib itself (PutnamBench pins a Mathlib checkout) builds into its own .lake.
    return (worktree / ".lake/packages/mathlib/.lake/build").exists() or (
        worktree / ".lake/build/lib/lean/Mathlib.olean"
    ).is_file()


def _index_state(row: dict, version: str) -> tuple[bool, float | None, bool]:
    """(indexed, seconds since lean started if an index build is in flight, last build failed)."""
    from datetime import UTC, datetime

    from arena import index

    if index.index_path(row["name"], version) is not None:
        return True, None, False
    try:
        log = index._path(row["name"], version).with_suffix(".log.jsonl")
        events = [json.loads(line) for line in log.read_text().splitlines()[-200:] if line.strip()]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return False, None, False
    if not events:
        return False, None, False
    last = events[-1]
    if last["event"] == "build_failed":
        return False, None, True
    started = next((e for e in reversed(events) if e["event"] == "lean_started"), None)
    if started is None or last["event"] in ("build_finished", "cache_hit"):
        return False, None, False
    return False, max(0.0, (datetime.now(UTC) - datetime.fromisoformat(started["at"])).total_seconds()), False


def _elapsed(started: str) -> float | None:
    from datetime import datetime

    try:
        return max(0.0, datetime.now().astimezone().timestamp() - datetime.fromisoformat(started).timestamp())
    except (TypeError, ValueError):
        return None


def snapshot(options: ProvisionOptions) -> dict:
    """Progress derived from artifacts on disk: object files, index databases, the lock, the logs."""
    work = _work(options)
    holder = scheduler.holder(PROVISION_LOCK) or scheduler.holder()
    running = holder is not None and str(holder.get("prefix", "")).startswith("provision")
    steps = []
    for row, step in work:
        measure = engine.measure_version(row)[0]
        needs_index = step["version"] == measure
        built = _built(step)
        indexed, index_seconds, index_failed = _index_state(row, measure) if needs_index and built else (False, None, False)
        steps.append((row, step, built, built and (indexed or not needs_index), index_seconds, index_failed))
    # The live row is in the workspace whose provision log was written last; rows an older run
    # skipped stay unfinished earlier in the order and must not be mistaken for it.
    live_name = None
    if running:
        logs = [(LOGS / f"{step['worktree'].name}.log") for _, step, *_ in steps]
        written = [(log.stat().st_mtime, log.stem) for log in set(logs) if log.exists()]
        live_name = max(written)[1] if written else None
    current = (
        next((i for i, item in enumerate(steps) if not item[3] and not item[5] and item[1]["worktree"].name == live_name), None)
        if running
        else None
    )
    groups: dict[str, list[int]] = {}
    for i, (_, step, *_rest) in enumerate(steps):
        groups.setdefault(step["worktree"].name, []).append(i)
    workspaces = []
    for name, indices in groups.items():
        done = sum(steps[i][3] for i in indices)
        total = len(indices)
        live = current in indices
        entry = {"name": name, "rows": total, "done": done, "current": None, "stage": "", "failed": None, "last": ""}
        fraction = done
        log_status = status(name)
        if log_status[2] and not log_status[3]:
            entry["last"] = log_status[1].removeprefix("done (").removesuffix(")")
        if log_status[3]:
            entry["last"] = f"{log_status[1].replace('see ', 'see ' + str(LOGS) + '/')}"
        # Indexes run in a pool beside the builds, so several rows of a workspace can be in flight at once.
        inflight = [
            (steps[i][0]["name"], steps[i][4])
            for i in indices
            if running and steps[i][2] and not steps[i][3] and steps[i][4] is not None and steps[i][4] < 1800
        ]
        if inflight:
            entry["current"] = inflight[0][0]
            entry["stage"] = "indexing " + ", ".join(f"{name.rsplit('.', 1)[-1][:28]} ({seconds:.0f}s)" for name, seconds in inflight)
            fraction += 0.5 * len(inflight)
        elif live:
            row, step, built, _, index_seconds, index_failed = steps[current]
            entry["current"] = row["name"]
            has_index = step["version"] == engine.measure_version(row)[0]
            if built and index_failed:
                entry["stage"], entry["failed"] = "index FAILED (see the index .log.jsonl)", "index"
            elif built:
                entry["stage"] = "indexing (lean" + (f", {index_seconds:.0f}s)" if index_seconds is not None else ", starting)")
                fraction += 0.5
            else:
                f, detail, finished, failed = log_status
                if failed:
                    entry["stage"], entry["failed"] = detail.replace("see ", "see " + str(LOGS) + "/"), "build"
                elif finished:  # the latest attempt is an earlier row's
                    entry["stage"] = "starting"
                else:
                    entry["stage"] = detail
                    fraction += f * (0.5 if has_index else 1.0)
        else:
            first = next((i for i in indices if not steps[i][3]), None)
            if first is not None:
                entry["stage"] = "waiting"
                if log_status[3]:
                    entry["failed"] = "build"
        index_failures = sum(1 for i in indices if steps[i][5])
        if index_failures and not live:
            entry["stage"] = f"{index_failures} index FAILED" + (f", {entry['stage']}" if entry["stage"] else "")
            entry["failed"] = entry["failed"] or "index"
        entry["fraction"] = fraction / total
        workspaces.append(entry)
    return {
        "running": running,
        "holder": holder if running else None,
        "elapsed": _elapsed(holder.get("started", "")) if running else None,
        "rows": len(steps),
        "rows_done": sum(item[3] for item in steps),
        "workspaces": workspaces,
        "workspaces_done": sum(w["done"] == w["rows"] for w in workspaces),
        "finished": all(item[3] for item in steps),
    }


def render(data: dict) -> str:
    holder = data["holder"]
    if data["running"]:
        elapsed = data["elapsed"]
        header = f"running: pid {holder.get('pid')} {holder.get('prefix')}" + (f", up {elapsed / 60:.0f} min" if elapsed else "")
    else:
        header = "not running"
    # Cells truncate rather than wrap, so the table keeps its shape at any terminal width.
    width = shutil.get_terminal_size((120, 40)).columns
    fixed = {"Workspace": 22, "Rows": 5, "Progress": BAR + 7, "Last": 12}
    now_width = max(16, width - sum(fixed.values()) - 3 * (len(fixed) + 1) - 1)
    table = Table(title=header)
    table.add_column("Workspace", no_wrap=True, width=fixed["Workspace"])
    table.add_column("Rows", no_wrap=True, justify="right", width=fixed["Rows"])
    table.add_column("Progress", no_wrap=True, width=fixed["Progress"])
    table.add_column("Now", no_wrap=True, overflow="ellipsis", width=now_width)
    table.add_column("Last", no_wrap=True, overflow="ellipsis", width=fixed["Last"])
    for w in data["workspaces"]:
        fraction = w["fraction"]
        filled = int(BAR * fraction)
        mark = "[red]✗[/]" if w["failed"] else "[green]✓[/]" if w["done"] == w["rows"] else "…"
        now = w["stage"] if not w["current"] or w["stage"].startswith("indexing ") else f"{w['current'][:36]}: {w['stage']}"
        table.add_row(
            f"{mark} {w['name']}",
            f"{w['done']}/{w['rows']}",
            escape(f"[{'█' * filled}{'·' * (BAR - filled)}]") + f" {100 * fraction:3.0f}%",
            escape(now),
            escape(w["last"]),
        )
    console = Console(record=True, width=width)
    with console.capture() as captured:
        console.print(table)
        console.print(
            f"rows {data['rows_done']}/{data['rows']}, workspaces {data['workspaces_done']}/{len(data['workspaces'])}"
            f"  ({time.strftime('%H:%M:%S')})"
        )
    return captured.get()


@dataclass(frozen=True)
class ProvisionOptions:
    row: str | None = None
    build_timeout: int = 4 * 3600
    full_cache: bool = False
    allow_full_fallback: bool = False
    version: list[str] = field(default_factory=list)
    primary: bool = False  # only the version the heartbeats are measured on
    rest: bool = False  # only the other versions
    dry_run: bool = False
    progress: bool = False
    watch: bool = False
    only: list[str] = field(default_factory=list)
    index_workers: int = 3  # parallel index builds; 1 leaves the cores to a campaign running beside it
    index_shards: int = 0  # Lean processes per index; 0 = physical cores, cut to what free memory holds
    json_output: Annotated[bool, Parameter(name="json")] = field(default=False, metadata={"flag": "--json"})


def execute(options: ProvisionOptions) -> int:
    if options.dry_run or options.progress:
        return _execute(options)
    active = scheduler.holder()
    if active is not None:
        _campaign_lock_error(active)
        return 1
    lock = scheduler.CampaignLock(PROVISION_LOCK)
    try:
        lock.acquire({"prefix": f"provision:{options.row or 'all'}", "argv": sys.argv})
    except scheduler.CampaignLocked:
        _campaign_lock_error(scheduler.holder(PROVISION_LOCK) or {})
        return 1
    try:
        return _execute(options)
    finally:
        lock.release()


def _campaign_lock_error(campaign: dict) -> None:
    print(
        f"a campaign (pid {campaign.get('pid', '?')}, prefix {campaign.get('prefix', '?')}, "
        f"started {campaign.get('started', '?')}) holds the lock; provisioning is refused",
        file=sys.stderr,
    )


def _execute(options: ProvisionOptions) -> int:
    if options.progress:
        while True:
            data = snapshot(options)
            if options.json_output:
                if not options.watch or data["finished"]:
                    print(json.dumps(data, ensure_ascii=False), flush=True)
            else:
                if options.watch:
                    print("\033[2J\033[H", end="")
                print(render(data), end="", flush=True)
            if not options.watch or data["finished"]:
                return 0
            time.sleep(3)
    work = _work(options)
    for row, step in work:
        print(
            f"{row['source']} {step['version']} {step['commit'][:12]} -> {step['worktree'].relative_to(ROOT)}"
            f"  {'build' if step['build'] else 'index'} {step['module'] or '(Mathlib cache only)'}"
        )
    if options.dry_run:
        return 0
    LOGS.mkdir(parents=True, exist_ok=True)
    failed = 0
    # Builds run one at a time (lake already uses every core); each row's index is one
    # single-core Lean run, so indexes run beside the builds in a small pool.
    from concurrent.futures import ThreadPoolExecutor

    from arena.index import build_index

    def index_row(name: str, version: str, worktree: str) -> None:
        result = build_index(name, version, options.index_shards or None)
        print(
            f"index   {worktree} {name}: {result['declarations']} declarations, "
            f"{result['bytes']} bytes in {result['seconds']:.3f}s",
            flush=True,
        )

    indexes = []
    with ThreadPoolExecutor(max_workers=max(1, options.index_workers)) as pool:
        for row, step in work:
            measure = engine.measure_version(row)[0]  # search reads only this toolchain's index
            log_path = LOGS / f"{row['source']}-{step['version']}.log"
            with log_path.open("a") as log:
                log.write(f"\n=== provisioning {step['worktree'].name} at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                try:
                    if step["build"]:
                        provision(step, log, options.build_timeout, not options.full_cache, options.allow_full_fallback)
                        print(f"ok      {step['worktree'].name}", flush=True)
                except (RuntimeError, subprocess.TimeoutExpired) as error:
                    failed += 1
                    print(f"FAILED  {step['worktree'].name}: {error}", file=sys.stderr, flush=True)
                    continue
            if step["version"] == measure:
                indexes.append((row["name"], pool.submit(index_row, row["name"], step["version"], step["worktree"].name)))
        for name, future in indexes:
            try:
                future.result()
            except (OSError, RuntimeError, ValueError) as error:
                failed += 1
                print(f"index FAILED {name}: {str(error)[:300]}", file=sys.stderr, flush=True)
    return 1 if failed else 0


cli_execute = execute


def _work(options: ProvisionOptions) -> list[tuple[dict, dict]]:
    # No --row provisions every benchmark row; a workspace and module two rows share is built once.
    rows = [row_for(options.row)] if options.row else [json.loads(line) for line in engine.benchmark_path().read_text().splitlines()]
    if options.only:  # row names or sources (e.g. putnambench)
        rows = [row for row in rows if row["name"] in options.only or row["source"] in options.only]
    work, seen = [], set()
    for row in rows:
        steps = [step for step in plan(row) if not options.version or step["version"] in options.version]
        if options.primary != options.rest:
            primary = engine.measure_version(row)[0]
            steps = [step for step in steps if (step["version"] == primary) == options.primary]
        for step in steps:
            # A module two rows share is built once, but every row still gets its own search index.
            key = (step["worktree"], step["module"])
            work.append((row, {**step, "build": key not in seen}))
            seen.add(key)
    return work
