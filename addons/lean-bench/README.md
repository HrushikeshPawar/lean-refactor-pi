# arena-lean-bench

Lean speed bench and load test against the shared Lean service.

- Entry point: `uv run arena-lean-bench bench` (speed gate against a recorded baseline) and `uv run arena-lean-bench load-test` (concurrent load run).
- `bench` reads `arena.engine` (problems, versions, workspaces) and `arena.lean_session` (the warm Lean service); `arena.provenance` records the run.
- `load-test` reads `arena.engine` for `RUNS_ROOT` and the same session service.
- Modules: `arena_lean_bench/cli.py` (commands), `lean_bench.py` (measure, compare, baseline), `lean_load.py` (workloads, report).
- Tests: `tests/`. Reports: `reports/`.
