# Addons

Operator tooling kept outside the core harness. Each is a uv workspace member with its own entry point; the core (`arena/`, `packages/arena-pi/`) never imports one, and `tests/test_core_boundary.py` enforces that.

- `dashboard/`: Live run dashboard and graph viewer: serves a run directory's ledger as a web page.
- `langfuse/`: Langfuse tracing: the Pi extension, trace join, judge and preflight receipt.
- `legacy-runs/`: Readers for run directories from before the v10 run schema: summaries, replay, era adapters.
- `lean-bench/`: Lean speed bench and load test against the shared Lean service.
- `check/`: Operator checks: certify, check, smoke, evaluate, tool schema and text budget.
- `hybrids/`: Cross-run proof recombination and the --previous submission diff.
- `accounts/`: Account quota, lane files and resume of usage-limited runs across Pi agent dirs.
- `fastcache/`: Per-process caches that make agent tool calls 2 to 4 times faster, output-identical. Loaded with `PYTHONPATH=addons/fastcache ARENA_FAST_CACHE=1`.
