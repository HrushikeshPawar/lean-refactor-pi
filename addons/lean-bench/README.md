# arena-lean-bench

Lean speed bench and load test against the shared Lean service.

Entry point: `arena-lean-bench` (`arena_lean_bench.cli:main`), with the commands `bench` and `load-test`.

Example:

	uv run arena-lean-bench bench --compare

`bench` measures Lean speed per row and compares it with a recorded baseline. `--compare` alone is the quick gate. `--full --compare` checks every row and toolchain the baseline holds. `--record` stores a new baseline. `load-test` runs concurrent checks (`--concurrency`, `--minutes`, `--rows`) against the same service. Both commands need provisioned workspaces and take real machine time, so run them on an idle machine and never in the fast test suite.

Core API it reads: `arena.engine` (problems, versions, workspaces, `RUNS_ROOT`), `arena.lean_session` (the warm Lean service) and `arena.provenance`, which stamps each report.

Modules: `cli.py`, `lean_bench.py` (measure, compare, baseline) and `lean_load.py` (workloads, report). Tests are in `tests/` and reports in `reports/`.
