# arena-legacy-runs

Readers for run directories written before the current `run_schema`. The core opens only current runs, so every reader of an older shape lives here.

Entry point: `arena-legacy-runs` (`arena_legacy_runs.cli:main`), with the commands `summary` and `replay`.

Example:

	uv run arena-legacy-runs summary runs/pi-budget/RUN_ID

`summary` prints the summary of an old run directory and writes nothing into it. `--json` prints it as JSON. `replay RUN --turn N` shows what one turn of a journaled run sent to the model, `--node` picks a turn by node, and `--raw` prints the stored payload bytes.

Modules: `adapters_v7_v8.py` (presents v7 and v8 run directories in the current shape), `summary.py`, `replay.py`, `run_report.py`.

Core API it reads: `arena.campaign` (`events`, `resolve_node_ref`, `map_view_from`), `arena.run_control`, `arena.spend`, `arena.scoring`, `arena.routes`, `arena.graph.Graph`, `arena.traces` (`expand_journal`), `arena.context.render_packet` and `arena.run_dir.RUN_SCHEMA`.

`arena-dashboard` imports `summary` and `replay` from this addon. This addon imports `arena_dashboard.viewer_data` for node labels, so the two are installed together.
