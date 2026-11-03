"""Facts and layout for `arena provision --progress`: index build logs, provision logs, live processes.

Everything reads files under /proc, `runs/cache/index` and `runs/provision`; nothing here calls Lean.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import statistics
import time
from datetime import datetime
from pathlib import Path

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.table import Table

PROCESS_NAMES = ("lean", "lake", "cache")


def epoch(text: str | None) -> float | None:
    try:
        stamp = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return (stamp if stamp.tzinfo else stamp.astimezone()).timestamp()


def duration(seconds: float | None) -> str:
    if seconds is None:
        return "?"
    seconds = round(seconds)
    if seconds < 90:
        return f"{seconds}s"
    if seconds < 5400:
        return f"{seconds // 60}m{seconds % 60:02d}s" if seconds < 600 else f"{round(seconds / 60)}m"
    return f"{seconds // 3600}h{seconds % 3600 // 60:02d}m"


def progress_bar(fraction: float, width: int = 40) -> str:
    """A rich-markup bar for an estimated fraction (bytes written against a similar finished index); capped at 99%
    until the build reports done, since the estimate can overshoot."""
    fraction = max(0.0, min(fraction, 0.99))
    filled = round(fraction * width)
    return f"[cyan]{'█' * filled}[/][dim]{'░' * (width - filled)}[/] {fraction * 100:3.0f}%"


def megabytes(size: float | None) -> str:
    return "?" if size is None else f"{size / 1e6:.0f}MB"


def read_events(log: Path) -> list[dict]:
    try:
        lines = log.read_text(errors="ignore").splitlines()
    except OSError:
        return []
    events = []
    for line in lines:
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    return events


def index_facts(path: Path, since: float | None) -> dict:
    """What the build log of one index file says. `since` (the provision run's start) separates an attempt in flight
    now from one an earlier, killed run left unfinished."""
    events = read_events(path.with_suffix(".log.jsonl"))
    facts = {
        "key": path.name,
        "done": path.is_file(),
        "failed": False,
        "error": None,
        "inflight": False,
        "shards": 1,
        "shards_done": 0,
        "started_at": None,
        "lean_started_at": None,
        "phase": "",
        "jsonl_bytes": 0,
        "reference_bytes": None,
        "seconds": None,
        "declarations": None,
        "finished_at": None,
        "row": None,
    }
    finished = next((e for e in reversed(events) if e["event"] == "build_finished" and not e.get("cached")), None)
    if finished:
        facts.update(seconds=finished.get("seconds"), declarations=finished.get("declarations"), finished_at=epoch(finished["at"]))
    start = next((i for i in range(len(events) - 1, -1, -1) if events[i]["event"] == "build_started"), None)
    if start is None:
        return facts
    attempt = events[start:]
    last = attempt[-1]["event"]
    facts["row"] = attempt[0].get("row")
    facts["started_at"] = epoch(attempt[0]["at"])
    facts["shards"] = int(attempt[0].get("shards") or 1)
    facts["shards_done"] = sum(e["event"] == "lean_finished" and not e.get("returncode") for e in attempt)
    lean = next((e for e in attempt if e["event"] == "lean_started"), None)
    facts["lean_started_at"] = epoch(lean["at"]) if lean else facts["started_at"]
    if last == "build_failed":
        facts["failed"] = not facts["done"]
        facts["error"] = next((e.get("error", "") for e in reversed(attempt) if e["event"] == "build_failed"), "").strip()
    elif last not in ("build_finished", "cache_hit") and since is not None and facts["started_at"] >= since - 1:
        facts["inflight"] = True
        loading = any(e["event"] == "sqlite_load_started" for e in attempt)
        facts["phase"] = "loading sqlite" if loading else "lean" if facts["shards_done"] < facts["shards"] else "merging"
        stem = path.with_suffix("").name
        parts = list(path.parent.glob(f"{stem}.shard*of*.jsonl")) or list(path.parent.glob(f"{stem}.jsonl"))
        facts["jsonl_bytes"] = sum(part.stat().st_size for part in parts if part.exists())
    return facts


def short_error(error: str, limit: int = 90) -> str:
    """One line for a table: a timeout keeps its wording, other errors keep their first non-empty line."""
    line = next((line.strip() for line in error.splitlines() if line.strip()), "unknown error")
    return line if len(line) <= limit else line[: limit - 1] + "…"


def finished_indexes(folder: Path) -> list[dict]:
    """Every finished (not cache-hit) index build any log remembers, oldest first."""
    records = []
    for log in folder.glob("*.log.jsonl"):
        attempt: dict = {}
        for event in read_events(log):
            if event["event"] == "build_started":
                attempt = {"row": event.get("row"), "version": event.get("version"), "commit": str(event.get("commit", ""))[:12], "shards": event.get("shards") or 1}
            elif event["event"] == "sqlite_load_started":
                attempt["jsonl_bytes"] = event.get("jsonl_bytes")
            elif event["event"] == "build_finished" and not event.get("cached") and attempt:
                records.append({**attempt, "kind": "index", "seconds": event.get("seconds"), "declarations": event.get("declarations"), "at": epoch(event["at"])})
    return sorted((r for r in records if r["at"] and r["seconds"]), key=lambda r: r["at"])


def project_median(records: list[dict], version: str | None, commit: str, field: str = "seconds") -> float | None:
    """Median of the newest five finished builds of the project; sharded runs only when any exist (they are faster)."""
    same = [r for r in records if r.get("version") == version and r.get("commit") == commit[:12] and r.get(field)]
    same = [r for r in same if r["shards"] > 1] or same
    values = [r[field] for r in same[-5:]]
    return statistics.median(values) if values else None


def global_median(records: list[dict], field: str = "seconds") -> float | None:
    """Fallback for a project with no history: the median of every sharded build, else of the per-project medians."""
    sharded = [r[field] for r in records if r.get("shards", 1) > 1 and r.get(field)]
    if sharded:
        return statistics.median(sharded)
    projects = {(r.get("version"), r.get("commit")) for r in records}
    medians = [m for p in projects if (m := project_median(records, p[0], p[1] or "", field))]
    return statistics.median(medians) if medians else None


def provision_sections(text: str) -> list[dict]:
    """Sections of one workspace's provision log, each with its commands and the exit lines that followed them."""
    sections = []
    for part in re.split(r"^=== provisioning ", text, flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        stamp = re.search(r"at (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", head)
        section = {"at": epoch(stamp[1].replace(" ", "T")) if stamp else None, "commands": []}
        for match in re.finditer(r"^\$ (.*?)  \(in .*\)$(.*?)(?=^\$ |\Z)", body, re.M | re.S):
            exit_line = re.search(r"\[exit (-?\d+) after (\d+)s\]", match[2])
            section["commands"].append(
                {"command": match[1], "exit": int(exit_line[1]) if exit_line else None, "seconds": int(exit_line[2]) if exit_line else None}
            )
        sections.append(section)
    return sections


def finished_builds(workspace: str, sections: list[dict]) -> list[dict]:
    records = []
    for section in sections:
        clock = section["at"]
        for command in section["commands"]:
            if clock is None or command["exit"] != 0:
                continue
            clock += command["seconds"]
            if command["command"].startswith("lake build"):
                records.append({"kind": "build", "row": command["command"].split()[-1], "workspace": workspace, "seconds": command["seconds"], "at": clock})
    return records


def log_failure(sections: list[dict], live: bool) -> str | None:
    """Why the newest command of a workspace's log ended badly; None when it passed or is still running."""
    last = next((s["commands"][-1] for s in reversed(sections) if s["commands"]), None)
    if last is None:
        return None
    name = " ".join(last["command"].split()[:3])
    if last["exit"]:
        return f"{name} exit {last['exit']} after {last['seconds']}s"
    if last["exit"] is None and not live:
        return f"{name} left no exit line (timeout or killed)"
    return None


def process_stats(root: Path, sample: float = 0.25) -> dict:
    """lean/lake/cache processes of this repo: count, CPU% over a short sample, resident memory, free memory."""
    ticks = os.sysconf("SC_CLK_TCK")
    page = os.sysconf("SC_PAGE_SIZE")

    def cpu_ticks(pid: str) -> int | None:
        try:
            fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            return int(fields[11]) + int(fields[12])
        except (OSError, IndexError, ValueError):
            return None

    found: dict[str, str] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            name = (entry / "comm").read_text().strip()
            if name not in PROCESS_NAMES:
                continue
            owned = str(root) in (entry / "cmdline").read_bytes().decode(errors="ignore") or str(os.readlink(entry / "cwd")).startswith(str(root))
        except OSError:
            continue
        if owned:
            found[entry.name] = name
    before = {pid: cpu_ticks(pid) for pid in found}
    started = time.monotonic()
    if found and sample:
        time.sleep(sample)
    span = max(time.monotonic() - started, 1e-3)
    cpu = rss = 0.0
    counts = dict.fromkeys(PROCESS_NAMES, 0)
    for pid, name in found.items():
        after = cpu_ticks(pid)
        if after is None or before[pid] is None:
            continue
        counts[name] += 1
        cpu += (after - before[pid]) / ticks / span * 100
        with contextlib.suppress(OSError, IndexError, ValueError):
            rss += int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * page
    available = None
    try:
        line = next(line for line in Path("/proc/meminfo").read_text().splitlines() if line.startswith("MemAvailable:"))
        available = int(line.split()[1]) * 1024
    except (OSError, StopIteration, ValueError):
        pass
    return {**counts, "cpu_percent": round(cpu), "cores": os.cpu_count(), "rss_gb": round(rss / 2**30, 1), "available_gb": None if available is None else round(available / 2**30, 1)}


def ago(at: float | None) -> str:
    return "" if at is None else f"{duration(max(0.0, time.time() - at))} ago"


def fraction_style(done: float, total: float) -> str:
    """Red below a third, yellow below two thirds, green otherwise; dim when there is nothing to do."""
    if not total:
        return "dim"
    ratio = done / total
    return "red" if ratio < 1 / 3 else "yellow" if ratio < 2 / 3 else "green"


def paint(text: str, style: str) -> str:
    return f"[{style}]{escape(text)}[/]" if style else escape(text)


def duration_style(seconds: float | None, median: float | None) -> str:
    if not seconds or not median:
        return ""
    return "green" if seconds <= median else "yellow" if seconds <= 2 * median else "red"


def memory_style(gigabytes: float) -> str:
    return "green" if gigabytes > 10 else "yellow" if gigabytes >= 5 else "red"


def render(data: dict, root: Path, color: bool = False) -> str:
    """The progress view as text; with `color` it carries ANSI escapes, otherwise it is plain."""
    width = shutil.get_terminal_size((120, 40)).columns
    console = Console(record=True, width=width, highlight=False, force_terminal=color, color_system="standard" if color else None, no_color=not color)

    def relative(path: str) -> str:
        return path.removeprefix(str(root) + "/")

    with console.capture() as captured:
        holder = data["holder"]
        if data["running"]:
            argv = " ".join((holder.get("argv") or [])[1:]) if holder.get("argv") else str(holder.get("prefix"))
            console.print(f"[bold]RUNNING pid {holder.get('pid')}  {escape(argv)}  up {duration(data['elapsed'])}[/]  ({time.strftime('%H:%M:%S')})")
        else:
            console.print(f"[bold]not running[/]  ({time.strftime('%H:%M:%S')})")
        primary, others, eta = data["primary"], data["others"], data["eta"]
        console.print(
            f"primary: rows {paint(f'{primary['rows_done']}/{primary['rows']}', fraction_style(primary['rows_done'], primary['rows']))}"
            f"  indexes {paint(f'{primary['indexes_done']}/{primary['indexes']}', fraction_style(primary['indexes_done'], primary['indexes']))}"
            f" ({primary['index_rows_shared']} rows share indexes)"
            f"  builds {paint(f'{primary['builds_done']}/{primary['builds']}', fraction_style(primary['builds_done'], primary['builds']))}"
            f"   other versions: builds {paint(f'{others['builds_done']}/{others['builds']}', fraction_style(others['builds_done'], others['builds']) if others['in_scope'] else 'dim')}"
            + ("" if others["in_scope"] else " [dim](not in this run)[/]")
        )
        parts = [f"{eta['indexes_left']} indexes ~{duration(eta['index_seconds'])} at ~{duration(eta['index_median'])} each", f"{eta['builds_left']} builds ~{duration(eta['build_seconds'])}"]
        if eta["seconds"] is None:
            left = "[dim]ETA unknown (no finished index to measure from)[/]"
        elif eta["indexes_left"] + eta["builds_left"] == 0:
            left = "[green]nothing left to build[/]"
        else:
            left = f"[bold cyan]ETA ~{duration(eta['seconds'])}[/] ({escape(', '.join(parts))})"
        console.print(left + (f", [bold red]{data['failed_items']} failed[/]" if data["failed_items"] else ""))
        ready = data["ready"]
        console.print("ready to run: " + (f"[bold green]{escape(', '.join(ready))}[/]" if ready else "[dim]none yet[/]"))
        now = data["now"]
        if data["running"]:
            console.print("\n[bold]Now[/]")
            for item in now["indexes"]:
                size = f"  jsonl {megabytes(item['jsonl_bytes'])}" + (f"/{megabytes(item['reference_bytes'])}" if item["reference_bytes"] else "")
                shards = paint(f"{item['shards_done']}/{item['shards']}", fraction_style(item["shards_done"], item["shards"]))
                console.print(
                    f"  index [bold]{escape(item['row'].rsplit('.', 1)[-1][:34])}[/] {escape('[' + item['workspace'] + ']')}  {escape(item['phase'])}  shards {shards}"
                    f"{escape(size)}  {escape(duration(item['elapsed']))} in, [cyan]~{duration(item['remaining'])} left[/]"
                )
                if item["reference_bytes"] and item["jsonl_bytes"] < item["reference_bytes"]:
                    console.print("    " + progress_bar(item["jsonl_bytes"] / item["reference_bytes"]))
                elif item["reference_bytes"]:
                    # This row imports more than its workspace's finished indexes: their size no longer bounds it.
                    console.print("    [yellow]larger than this workspace's other indexes; still writing, size unknown[/]")
            for item in now["builds"]:
                modules = f"  modules {item['modules']}" if item["modules"] else ""
                console.print(f"  build [bold]{escape(item['workspace'])}[/]  {escape(item['stage'])}{escape(modules)}")
            if not now["indexes"] and not now["builds"]:
                console.print("  [dim](idle between steps)[/]")
            p = now["processes"]
            if p:
                free = f", [{memory_style(p['available_gb'])}]{p['available_gb']} GB free[/]" if p["available_gb"] is not None else ""
                console.print(f"  processes: lean {p['lean']}, lake {p['lake']}, cache {p['cache']}  CPU {p['cpu_percent']}% of {p['cores'] * 100}%  RSS {p['rss_gb']} GB{free}")
        table = Table(box=box.SIMPLE_HEAD, show_edge=False, padding=(0, 1), pad_edge=False, title_justify="left")
        table.add_column("Workspace", no_wrap=True, width=24)
        table.add_column("Rows", no_wrap=True, justify="right", width=7)
        table.add_column("Indexes", no_wrap=True, width=12)
        table.add_column("Builds", no_wrap=True, justify="right", width=7)
        table.add_column("Last finished", no_wrap=True, width=19, overflow="ellipsis")
        table.add_column("State", no_wrap=True, overflow="ellipsis", ratio=1)
        for w in data["workspaces"]:
            mark = "[red]✗[/]" if w["failed"] else "[green]✓[/]" if w["ready"] else "[yellow]…[/]"
            shared = f" ×{w['index_rows_shared']}" if w["index_rows_shared"] else ""
            indexes = paint(f"{w['indexes_done']}/{w['indexes_needed']}{shared}", fraction_style(w["indexes_done"], w["indexes_needed"])) if w["indexes_needed"] else "[dim]-[/]"
            last = f"{w['last_kind']} {duration(w['last_seconds'])}" if w["last_kind"] else ""
            if w["failed"] and w["failure"]:
                state = f"[red]{escape(short_error(w['failure'], 60))}[/]"
            elif w["ready"]:
                state = "[green]READY[/]"
            else:
                state = paint(w["stage"], "dim" if w["stage"] == "waiting" else "yellow")
            table.add_row(
                f"{mark} {escape(w['name'])}",
                paint(f"{w['done']}/{w['rows']}", fraction_style(w["done"], w["rows"])),
                indexes,
                paint(f"{w['builds_done']}/{w['builds_needed']}", fraction_style(w["builds_done"], w["builds_needed"]) if w["builds_needed"] else "dim"),
                escape(last),
                state,
            )
        console.print()
        console.print(table)
        if data["recent"]:
            console.print("[bold]Recently finished[/]")
            for r in data["recent"]:
                extra = f", {r['declarations']} declarations" if r.get("declarations") else ""
                took = paint(duration(r["seconds"]), duration_style(r["seconds"], r.get("median")))
                console.print(f"  {escape(f'{r['kind']:5} {r['label'].rsplit('.', 1)[-1][:40]}')}  {took}{escape(extra)}  [dim]{escape(ago(r['at']))}[/]")
        if data["failures"]:
            console.print("[bold red]Failures[/]")
            for f in data["failures"]:
                console.print(f"  [red]{escape(f['item'])}: {escape(short_error(f['reason']))}  log: {escape(relative(f['log']))}[/]", soft_wrap=True)
        console.print(f"rows {data['rows_done']}/{data['rows']}, workspaces {data['workspaces_done']}/{len(data['workspaces'])}")
    return captured.get()
