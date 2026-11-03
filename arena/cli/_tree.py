"""The ``arena`` command line and its command tree."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from arena import engine
from arena.cli.campaigns import CampaignOptions
from arena.cli.check_models import CheckModelsOptions
from arena.cli.doctor import DoctorOptions
from arena.cli.protocol import ProtocolOptions
from arena.cli.provision import ProvisionOptions
from arena.cli.run import RunOptions

ROOT = Path(__file__).resolve().parents[2]
app = App(name="arena", help="Lean Refactor Arena harness.", result_action="return_value")
_DEFAULT_DOCTOR_OPTIONS = DoctorOptions()
_DEFAULT_PROVISION_OPTIONS = ProvisionOptions()


def load_env(path: Path = ROOT / ".env") -> list[str]:
    """Export unset ``KEY=value`` entries from ``path`` without printing their values."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return []
    exported = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.removeprefix("export ").strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value
            exported.append(key)
    return exported


@app.command()
def run(options: Annotated[RunOptions, Parameter(name="*")]) -> int:
    load_env()
    from arena.cli.run import execute

    return execute(options)


_DEFAULT_CAMPAIGN = CampaignOptions()  # every default is the submission configuration


@app.command()
def campaign(options: Annotated[CampaignOptions, Parameter(name="*")] = _DEFAULT_CAMPAIGN) -> int:
    load_env()
    from arena.cli.campaigns import cli_execute

    return cli_execute(options)


submit_app = App(name="submit", result_action="return_value")
app.command(submit_app)


@submit_app.command(name="budget-table")
def submit_budget_table(*, name: str = "final") -> int:
    """Write budget.md and budget.tex from runs/submission/NAME/provenance.json."""
    from arena.submit.budget import write_tables

    for path in write_tables(name):
        print(path)
    return 0


@submit_app.default
def submit(
    *,
    name: str = "final",
    prefix: str = "final",
    runs: Annotated[list[str], Parameter(name="runs", consume_multiple=True, negative=())] = (),  # type: ignore[assignment]
    max_cold: int = 5,
    ceiling_usd: float = 3.0,
    discover: bool = False,
    archive: bool = False,
    commit: str | None = None,
    overwrite: bool = False,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    """Prepare a competition submission under `runs/submission/<name>/`.

    Prepares files only. The owner uploads. Nothing in this command contacts a network service.

    Upload sequence, from the submission checklist:
    1. Check that proofs.jsonl and provenance.json agree and that per-problem spend stays within
       the chosen track's limit. The closed-track maximum is $3.00 per problem, summed over every
       contributing run and reported when a row exceeds it.
    2. The owner uploads proofs.jsonl under Submit → Proofs and chooses the track. A first
       successful submission claims the username and shows a key once; later submissions replace
       the current leaderboard entry.
    3. Compare the official worker's theorem-by-theorem result with the local proxy. A subset
       upload is allowed, but unsubmitted benchmark rows score zero in the overall average.
    4. Upload code.zip under Submit → Code, which is already open, and submit the
       technical report to OpenReview by November 8, 2026.

    By default every run under runs/pi-budget whose id starts with `<prefix>-` (campaign default `final`)
    is considered and each row takes its best verified proof. `--runs RUN_ID ...` names runs explicitly;
    then each row comes from one named run and two runs for one row are refused. `--archive` needs
    `--commit REF`, a code commit (not a GitButler workspace commit; HEAD must be clean).
    Cross-run hybrids and the diff against an earlier submission
    are in `arena-hybrids submit`.
    """
    from rich.console import Console

    from arena.submit import SubmitError, build_submission
    from arena.submit.select import discover_runs

    console = Console(stderr=True)

    def on_progress(event: dict) -> None:
        if event.get("phase") == "cold":
            console.print(f"{event.get('row')}: cold-checking {event.get('candidate')}")
        elif event.get("phase") == "fail":
            console.print(
                f"[red]{event.get('row')} {event.get('candidate')}: {'; '.join(event.get('reasons') or [])}[/red]"
            )

    try:
        named = list(runs)
        if not named:
            named = discover_runs(prefix)
            print(f"submit: {len(named)} runs with prefix {prefix}-", file=sys.stderr)
        result = build_submission(
            name,
            named,
            single_run=bool(runs),
            max_cold=max_cold,
            ceiling_usd=ceiling_usd,
            discover=discover,
            archive=archive,
            commit=commit,
            overwrite=overwrite,
            progress=on_progress,
        )
    except SubmitError as error:
        print(f"submit: {error}", file=sys.stderr)
        return 2
    if not json_output:
        for item in [*result.rows, *({"name": b["row"], **b} for b in result.blocked if b.get("versions"))]:
            states = " ".join(f"{version} {state}" for version, state in (item.get("versions") or {}).items())
            print(f"{item['name']}: {states}", file=sys.stderr)
    if json_output:
        print(
            json.dumps(
                {
                    "code": result.code,
                    "directory": str(result.directory),
                    "missing": result.missing,
                    "blocked": result.blocked,
                    "skipped": result.skipped,
                },
                ensure_ascii=False,
            )
        )
    elif result.code == 0:
        if result.skipped:
            print(
                f"skipped {len(result.skipped)} rows (no candidate passed every gate): {', '.join(result.skipped)}",
                file=sys.stderr,
            )
        print(result.directory)
    else:
        print(f"blocked: {result.directory / 'blocked.json'}", file=sys.stderr)
    return result.code


@app.command()
def provision(options: Annotated[ProvisionOptions, Parameter(name="*")] = _DEFAULT_PROVISION_OPTIONS) -> int:
    from arena.cli.provision import cli_execute

    return cli_execute(options)


@app.command(show=False)
def protocol(options: Annotated[ProtocolOptions, Parameter(name="*")]) -> int:
    from arena.cli.protocol import execute

    return execute(options)


_DEFAULT_CHECK_MODELS = CheckModelsOptions()


@app.command()
def check_models(options: Annotated[CheckModelsOptions, Parameter(name="*")] = _DEFAULT_CHECK_MODELS) -> int:
    """Live smoke check (costs a few cents): both profile models answer and our cost matches OpenRouter's bill."""
    from arena.cli.check_models import execute

    return execute(options, load_env())


@app.command()
def doctor(options: Annotated[DoctorOptions, Parameter(name="*")] = _DEFAULT_DOCTOR_OPTIONS) -> int:
    from arena.cli.doctor import execute

    return execute(options)


@app.command()
def fetch_official(revision: str | None = None) -> int:
    """Download the pinned organizer files into vendor/; --revision fetches another arena-space revision, unverified."""
    from arena.cli.fetch_official import execute

    return execute(revision)


bench_app = App(name="bench", help="Benchmark file tools.")
app.command(bench_app)


@bench_app.command(name="check")
def bench_check_command() -> int:
    """Day-one check of the benchmark file: statements, lengths, heartbeats, missing workspaces, disk."""
    from arena.cli.bench_check import execute

    return execute()


index_app = App(name="index", help="Build and inspect offline declaration indexes.")
app.command(index_app)


@index_app.command(name="build")
def index_build(
    row: str,
    version: str | None = None,
    shards: int = 0,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    from arena import index

    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(pulse_style="cyan"),
            TimeElapsedColumn(),
            transient=True,
            console=Console(stderr=True),
        ) as progress:
            task = progress.add_task(f"Indexing {row} declarations", total=None)
            result = index.build_index(row, version, shards or None)
            progress.update(task, description="Declaration index ready")
            progress.stop_task(task)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"index FAILED: {error}", file=sys.stderr)
        return 1
    if json_output:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    else:
        cached = " cached" if result["cached"] else ""
        print(
            f"{result['path']}  {result['declarations']} declarations  {result['bytes']} bytes  "
            f"{result['seconds']:.3f}s{cached}"
        )
    return 0


@index_app.command(name="status")
def index_status(
    row: str | None = None,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    from arena import index

    rows = (
        [engine.problem(row)]
        if row
        else [json.loads(line) for line in engine.benchmark_path().read_text().splitlines()]
    )
    items = []
    for item in rows:
        for version, _commit in engine.versions(item):
            path = index.index_path(item["name"], version)
            exists = path is not None
            items.append(
                {
                    "row": item["name"],
                    "version": version,
                    "present": exists,
                    "path": str(path) if exists else None,
                    "bytes": path.stat().st_size if exists else None,
                    "age_seconds": max(0.0, time.time() - path.stat().st_mtime) if exists else None,
                }
            )
    if json_output:
        print(json.dumps({"items": items}, ensure_ascii=False, sort_keys=True))
    else:
        for item in items:
            state = "present" if item["present"] else "missing"
            detail = f"{item['path']}  {item['bytes']} bytes  {item['age_seconds']:.0f}s old" if item["present"] else ""
            print(f"{item['row']} {item['version']}: {state} {detail}".rstrip())
    return 0


lean_app = App(name="lean", help="Manage Lean sessions.")
app.command(lean_app)


@lean_app.command(name="serve")
def serve_lean(service_dir: Path | None = None) -> int:
    from arena.cli.lean import serve

    return serve(service_dir)


@lean_app.command()
def status(json_output: Annotated[bool, Parameter(name="json")] = False) -> int:
    from arena.cli.lean import status as show_status

    return show_status(json_output)


@lean_app.command()
def stop() -> int:
    from arena.cli.lean import stop as stop_service

    return stop_service()


@lean_app.command()
def health(run: str, json_output: Annotated[bool, Parameter(name="json")] = False) -> int:
    from arena.cli.lean import health as show_health

    return show_health(run, json_output)
