"""The ``arena-lean-bench`` command line: Lean speed bench and load test against the shared Lean service."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from arena import engine
from arena_lean_bench import lean_bench
from arena_lean_bench.lean_load import LeanLoadOptions, cli_execute

app = App(name="arena-lean-bench", help="Lean speed bench and load test.", result_action="return_value")
_DEFAULT_LEAN_LOAD_OPTIONS = LeanLoadOptions()


@app.command(name="load-test")
def load_test(
    options: Annotated[LeanLoadOptions, Parameter(name="*")] = _DEFAULT_LEAN_LOAD_OPTIONS,
) -> int:
    return cli_execute(options)


@app.command()
def bench(
    rows: Annotated[list[str] | None, Parameter(name="rows", consume_multiple=True)] = None,
    versions: str = "first",
    repeats: int = 5,
    timeout: float = 180,
    out: Path | None = None,
    record: Path | None = None,
    compare: Path | None = None,
    tolerance_p50: float = 0.10,
    tolerance_p95: float = 0.20,
    force: bool = False,
    full: bool = False,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    """Measure Lean speed and compare it with a recorded baseline.

    The quick gate (`--compare` alone: Core, Putnam and CSLib on their first toolchain, about 6 minutes) runs at the end
    of every Lean ticket. The full gate (`--full --compare`: every row and toolchain the baseline holds, ArkLib's four
    included, about 25 minutes) runs after 08d and 12, and whenever the quick gate fails.

    Run once at the end of every ticket that touches Lean machinery: 08a, 08b, 08c, 08d, 10b, 12. Never in the fast suite. If it fails right after other large Lean work (another workspace, a campaign, a reboot), run it once more: the first run refills the page cache. A figure that fails both runs is a regression. The table shows each row's CPU clock and temperature while its checks ran: a hot laptop runs every long check slower by about as much as its clock fell.
    """
    from datetime import datetime

    chosen: str | dict[str, list[str]] = versions
    if full:
        if compare is None:
            print("--full measures the toolchains the baseline holds: pass --compare <baseline>")
            return 2
        try:
            chosen = lean_bench.baseline_versions(lean_bench.load_baseline(compare))
        except ValueError as error:
            print(error)
            return 2
    requested_rows = rows is not None
    selected_rows = rows or list(chosen if isinstance(chosen, dict) else lean_bench.QUICK_ROWS)
    selected_out = out or engine.RUNS_ROOT / "analysis/bench" / datetime.now().strftime("%Y%m%d-%H%M%S")
    if not requested_rows:
        available = []
        for name in selected_rows:
            try:
                row = engine.problem(name)
                toolchains = engine.versions(row)
                if isinstance(chosen, dict):
                    selected = [pair for pair in toolchains if pair[0] in chosen.get(name, [])]
                else:
                    selected = toolchains if versions == "all" else toolchains[:1]
                if any(engine.workspace(row, v, c).is_dir() for v, c in selected):
                    available.append(name)
                else:
                    print(f"skip {name}: no requested workspace is provisioned")
            except (KeyError, ValueError):
                print(f"skip {name}: benchmark row is unavailable")
        selected_rows = available
    if not selected_rows:
        print("No benchmark rows have provisioned workspaces; skipped.")
        return 0
    try:
        if record is not None and record.exists() and not force:
            raise FileExistsError(f"refusing to overwrite {record}; pass --force")
        baseline = lean_bench.load_baseline(compare) if compare is not None else None
        if baseline is not None and baseline["settings"]["repeats"] != repeats:
            raise ValueError(
                f"baseline repeats ({baseline['settings']['repeats']}) differ from requested repeats ({repeats})"
            )
        measured = lean_bench.measure(selected_rows, chosen, repeats, timeout, selected_out)
        old_record = None
        if record is not None:
            old_record = lean_bench.write_baseline(record, measured, force)
        if json_output:
            print(json.dumps(measured, indent=2))
        else:
            print(measured["measurement_note"])
            lean_bench.print_table(measured)
        if old_record is not None:
            _print_bench_comparison(old_record, {**old_record, **measured})
        for warning in lean_bench.cold_cache_warnings(measured):
            print(warning)
        if baseline is not None:
            for warning in lean_bench.cpu_speed_warnings(baseline, measured):
                print(warning)
            regressions = lean_bench.compare(baseline, measured, tolerance_p50, tolerance_p95)
            print(lean_bench.format_report(regressions))
            return 1 if regressions else 0
    except FileNotFoundError as error:
        print(error)
        return 2
    except (OSError, ValueError, RuntimeError) as error:
        print(error)
        return 2
    return 0


def _print_bench_comparison(old: dict, new: dict) -> None:
    from rich.console import Console
    from rich.table import Table

    table = Table(title="Recorded baseline compared with new figures")
    for heading in ("Row", "Toolchain", "Figure", "Old", "New"):
        table.add_column(heading)
    for row, toolchains in new.get("rows", {}).items():
        for toolchain, result in toolchains.items():
            prior = old.get("rows", {}).get(row, {}).get(toolchain)
            old_values = {} if prior is None else lean_bench._figure_values(prior)
            new_values = lean_bench._figure_values(result)
            for figure in sorted(set(old_values) | set(new_values)):
                before, after = old_values.get(figure), new_values.get(figure)
                table.add_row(
                    row,
                    toolchain,
                    figure,
                    str(before) if before is not None else "-",
                    str(after) if after is not None else "-",
                )
    Console().print(table)


def main() -> None:
    result = app(sys.argv[1:])
    sys.exit(result if isinstance(result, int) else 0)
