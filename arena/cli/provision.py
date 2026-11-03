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
import signal
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter

from arena import engine, scheduler
from arena.cli import provision_check, provision_view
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


def _index_detail(row: dict, version: str, since: float | None) -> dict | None:
    """Facts about the row's index file (see provision_view.index_facts); None when the row cannot name one."""
    from arena import index

    try:
        path = index.index_path(row["name"], version) or index._path(row["name"], version)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None
    return provision_view.index_facts(path, since)


def _elapsed(started: str) -> float | None:
    from datetime import datetime

    try:
        return max(0.0, datetime.now().astimezone().timestamp() - datetime.fromisoformat(started).timestamp())
    except (TypeError, ValueError):
        return None


def snapshot(options: ProvisionOptions) -> dict:
    """Progress derived from artifacts on disk: object files, index databases, the lock, the logs."""
    from dataclasses import replace

    view = provision_view
    work = _work(options)
    holder = scheduler.holder(PROVISION_LOCK) or scheduler.holder()
    running = holder is not None and str(holder.get("prefix", "")).startswith("provision")
    since = view.epoch(holder.get("started", "")) if running else None
    details: dict[str, dict | None] = {}
    steps = []
    for row, step in work:
        measure = engine.measure_version(row)[0]
        needs_index = step["version"] == measure
        built = _built(step)
        detail = _index_detail(row, measure, since) if needs_index else None
        if detail is not None:
            detail = details.setdefault(detail["key"], detail)
        done = built and (not needs_index or bool(detail and detail["done"]))
        failed = bool(built and needs_index and detail and detail["failed"])
        steps.append({"row": row, "step": step, "built": built, "needs_index": needs_index, "index": detail, "done": done, "failed": failed})
    # The live row is in the workspace whose provision log was written last; rows an older run
    # skipped stay unfinished earlier in the order and must not be mistaken for it.
    live_name = None
    if running:
        written = [(log.stat().st_mtime, log.stem) for log in {LOGS / f"{s['step']['worktree'].name}.log" for s in steps} if log.exists()]
        live_name = max(written)[1] if written else None
    groups: dict[str, list[dict]] = {}
    for item in steps:
        groups.setdefault(item["step"]["worktree"].name, []).append(item)

    folder = engine.RUNS_ROOT / "cache" / "index"
    finished = view.finished_indexes(folder)
    build_records: list[dict] = []
    cache_seconds: list[int] = []
    workspaces, failures, builds_now, indexes_now = [], [], [], []
    for name, items in groups.items():
        log_path = LOGS / f"{name}.log"
        sections = view.provision_sections(log_path.read_text(errors="ignore") if log_path.exists() else "")
        records = view.finished_builds(name, sections)
        build_records += records
        cache_seconds += [c["seconds"] for sec in sections for c in sec["commands"] if c["exit"] == 0 and "cache get" in c["command"]]
        log_status = status(name)
        live = running and name == live_name
        done = sum(i["done"] for i in items)
        keys = {i["index"]["key"]: i["index"] for i in items if i["needs_index"] and i["index"]}
        shared_rows = Counter(i["index"]["key"] for i in items if i["needs_index"] and i["index"])
        build_items = [i for i in items if i["step"].get("build", True)]
        entry = {
            "name": name,
            "rows": len(items),
            "done": done,
            "ready": done == len(items),
            "current": None,
            "stage": "",
            "failed": None,
            "failure": None,
            "failure_log": None,
            "last": "",
            "last_kind": "",
            "last_seconds": None,
            "last_at": None,
            "indexes_needed": len(keys),
            "indexes_done": sum(d["done"] for d in keys.values()),
            "index_rows_shared": max([n for n in shared_rows.values() if n > 1], default=0),
            "builds_needed": len(build_items),
            "builds_done": sum(i["built"] for i in build_items),
        }
        # Last finished item: the newest of this workspace's index builds and provision-log builds.
        candidates = [{"kind": "build", "seconds": r["seconds"], "at": r["at"]} for r in records]
        candidates += [{"kind": "index", "seconds": d["seconds"], "at": d["finished_at"]} for d in keys.values() if d["done"] and d["seconds"] and d["finished_at"]]
        if candidates:
            newest = max(candidates, key=lambda c: c["at"] or 0)
            entry.update(last_kind=newest["kind"], last_seconds=newest["seconds"], last_at=newest["at"], last=f"{newest['kind']} {view.duration(newest['seconds'])}")
        fraction = float(done)
        inflight = [i for i in items if running and i["built"] and not i["done"] and i["index"] and i["index"]["inflight"]]
        mine = []
        for i in inflight:
            if i["index"]["key"] not in {d["key"] for d in mine}:
                mine.append(_inflight_index(i["index"], i, name, finished))
        indexes_now += mine
        if mine:
            entry["current"] = inflight[0]["row"]["name"]
            entry["stage"] = "indexing " + ", ".join(f"{d['row'].rsplit('.', 1)[-1][:28]} (shards {d['shards_done']}/{d['shards']}, {d['elapsed']:.0f}s)" for d in mine)
            fraction += 0.5 * len(mine)
        unfinished = [i for i in items if not i["done"]]
        first_open = next((i for i in unfinished if not i["failed"]), None)
        if first_open is not None and not mine:
            if not live:
                entry["stage"] = "waiting"
            else:
                entry["current"] = first_open["row"]["name"]
                if first_open["built"]:
                    entry["stage"] = "indexing (starting)"
                    fraction += 0.5
                else:
                    fraction_log, text, finished_log, failed_log = log_status
                    if failed_log:
                        entry["stage"] = text
                    elif finished_log:  # the latest attempt is an earlier row's
                        entry["stage"] = "starting"
                    else:
                        entry["stage"] = text
                        fraction += fraction_log * (0.5 if first_open["needs_index"] else 1.0)
                        modules = re.search(r"(\d+/\d+) modules", text)
                        builds_now.append({"workspace": name, "stage": re.sub(r" \d+/\d+ modules", "", text), "modules": modules[1] if modules else None})
        # Failures: index builds that ended in an error, and a provision-log command that failed or never finished.
        for key, detail in keys.items():
            if detail["failed"] and any(i["built"] and i["index"] is detail for i in items):
                failures.append({"item": f"{name} index {detail['row'] or key}", "reason": detail["error"] or "build failed", "log": str(folder / key.replace(".sqlite", ".log.jsonl"))})
                entry["failed"] = "index"
        build_reason = view.log_failure(sections, live) if any(not i["built"] for i in unfinished) else None
        if build_reason:
            failures.append({"item": f"{name} build", "reason": build_reason, "log": str(LOGS / f"{name}.log")})
            entry["failed"] = "build"
        if entry["failed"]:
            first = next(f for f in failures if f["item"].startswith(name + " "))
            entry["failure"], entry["failure_log"] = first["reason"], first["log"]
            if entry["stage"] in ("", "waiting"):
                entry["stage"] = f"{entry['failed']} FAILED"
        entry["fraction"] = fraction / len(items)
        workspaces.append(entry)

    # Header numbers. Rows that share an index file count it once.
    primary_items = [i for i in steps if i["needs_index"]]
    other_items = [i for i in steps if not i["needs_index"] and i["step"].get("build", True)]
    index_files = {i["index"]["key"]: i["index"] for i in primary_items if i["index"]}
    others = {"builds": len(other_items), "builds_done": sum(i["built"] for i in other_items), "in_scope": True}
    if options.primary and not options.rest:  # the other versions are not part of this run; still say what is pending
        extra = [s for _, s in _work(replace(options, primary=False, rest=True)) if s.get("build", True)]
        others.update(builds=len(extra), builds_done=sum(_built(s) for s in extra), in_scope=False)
    primary_builds = [i for i in primary_items if i["step"].get("build", True)]
    primary = {
        "rows": len(primary_items),
        "rows_done": sum(i["done"] for i in primary_items),
        "indexes": len(index_files),
        "indexes_done": sum(d["done"] for d in index_files.values()),
        "index_rows_shared": sum(1 for i in primary_items if i["index"]) - len(index_files),
        "builds": len(primary_builds),
        "builds_done": sum(i["built"] for i in primary_builds),
    }
    build_typical = statistics.median([r["seconds"] for r in build_records]) if build_records else None
    recent = sorted(
        [
            {
                "kind": r["kind"],
                "label": r["row"],
                "seconds": r["seconds"],
                "declarations": r.get("declarations"),
                "at": r["at"],
                "median": provision_view.project_median(finished, r.get("version"), str(r.get("commit", ""))) if r["kind"] == "index" else build_typical,
            }
            for r in finished + build_records
        ],
        key=lambda r: r["at"],
    )[-5:][::-1]
    return {
        "running": running,
        "holder": holder if running else None,
        "elapsed": _elapsed(holder.get("started", "")) if running else None,
        "rows": len(steps),
        "rows_done": sum(i["done"] for i in steps),
        "primary": primary,
        "others": others,
        "eta": _eta(steps, indexes_now, build_records, cache_seconds, finished),
        "ready": sorted(w["name"] for w in workspaces if w["ready"] and any(i["needs_index"] for i in groups[w["name"]])),
        "now": {"indexes": indexes_now, "builds": builds_now, "processes": view.process_stats(ROOT) if running else None},
        "recent": recent,
        "failures": failures,
        "failed_items": len(failures),
        "workspaces": workspaces,
        "workspaces_done": sum(w["done"] == w["rows"] for w in workspaces),
        "finished": all(i["done"] for i in steps),
    }


def _inflight_index(detail: dict, item: dict, workspace: str, finished: list[dict]) -> dict:
    view = provision_view
    elapsed = max(0.0, time.time() - (detail["lean_started_at"] or detail["started_at"]))
    version, commit = item["step"]["version"], str(item["step"].get("commit", ""))[:12]
    median = view.project_median(finished, version, commit) or view.global_median(finished)
    sizes = [r["jsonl_bytes"] for r in finished if r.get("version") == version and r.get("commit") == commit and r.get("jsonl_bytes")]
    return {
        "key": detail["key"],
        "row": detail["row"] or item["row"]["name"],
        "workspace": workspace,
        "version": version,
        "phase": detail["phase"],
        "shards": detail["shards"],
        "shards_done": detail["shards_done"],
        "elapsed": elapsed,
        "remaining": None if median is None else max(0.0, median - elapsed),
        "jsonl_bytes": detail["jsonl_bytes"],
        "reference_bytes": statistics.median(sizes[-5:]) if sizes else None,
    }


def _eta(steps: list[dict], indexes_now: list[dict], build_records: list[dict], cache_seconds: list[int], finished: list[dict]) -> dict:
    """Seconds left: in-flight remainders plus every unstarted, unfailed unit at its project's median duration.
    Rows sharing an index file count once; indexes and builds share the cores, so their times add."""
    view = provision_view
    pending: dict[str, dict] = {}
    for i in steps:
        detail = i["index"]
        if i["needs_index"] and detail and not detail["done"] and not detail["failed"] and not detail["inflight"]:
            pending.setdefault(detail["key"], i)
    index_median = view.global_median(finished)
    index_total = sum(
        view.project_median(finished, i["step"]["version"], str(i["step"].get("commit", ""))) or index_median or 0.0 for i in pending.values()
    )
    build_seconds = [r["seconds"] for r in build_records]
    build_median = statistics.median(build_seconds) if build_seconds else None
    unbuilt = [i for i in steps if i["step"].get("build", True) and not i["built"]]
    # A workspace with nothing built yet also pays for its Mathlib cache fetch once.
    fresh = {i["step"]["worktree"] for i in unbuilt} - {i["step"]["worktree"] for i in steps if i["built"]}
    build_total = len(unbuilt) * (build_median or 0.0) + len(fresh) * (statistics.median(cache_seconds) if cache_seconds else 0.0)
    index_total += sum(d["remaining"] or 0.0 for d in indexes_now)
    seconds = index_total + build_total if index_median is not None or not (pending or indexes_now) else None
    return {
        "seconds": seconds,
        "indexes_left": len(pending) + len(indexes_now),
        "index_median": index_median,
        "index_seconds": index_total,
        "builds_left": len(unbuilt),
        "build_median": build_median,
        "build_seconds": build_total,
    }


def render(data: dict, color: bool = False) -> str:
    return provision_view.render(data, ROOT, color)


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
    check: bool = False  # only report what is found or missing; build nothing
    workspaces_dir: str | None = None  # existing Lean projects to reuse (also $ARENA_WORKSPACES_DIR)
    json_output: Annotated[bool, Parameter(name="json")] = field(default=False, metadata={"flag": "--json"})


def execute(options: ProvisionOptions) -> int:
    if options.dry_run or options.progress or options.check:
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
                print(render(data, sys.stdout.isatty()), end="", flush=True)
            if not options.watch or data["finished"]:
                return 0
            time.sleep(3)
    work = _work(options)
    if options.check or not options.dry_run:
        lines, todo = provision_check.report(work, provision_check.extra_roots(options.workspaces_dir), _built, link=not options.check)
        print("\n".join(lines))
        print(f"{len(lines) - len(todo)} found, {len(todo)} missing" + ("" if not todo else f"; {provision_check.HINT}"), flush=True)
        if options.check:
            return 1 if todo else 0
        have = provision_check.installed_toolchains()
        for version in sorted({s["version"] for _, s in todo} - have):
            if have:  # elan answered: install only what it lacks
                subprocess.run(["elan", "toolchain", "install", version], check=False)
        work = [(row, {**step, "build": step["build"] and (row, step) in todo}) for row, step in work]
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

    def stop(number, frame):
        raise KeyboardInterrupt

    for number in (signal.SIGTERM, signal.SIGHUP):  # Ctrl-C already raises; make a kill stop the same way
        signal.signal(number, stop)
    engine.reopen_owned_children()
    pool = ThreadPoolExecutor(max_workers=max(1, options.index_workers))
    try:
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
    except BaseException:
        engine.kill_owned_children()
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    pool.shutdown()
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
