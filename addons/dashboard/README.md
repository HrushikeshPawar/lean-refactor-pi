# arena-dashboard

Serves a run directory's ledger as a live web page with a candidate graph, and exports a static graph.

Entry point: `arena-dashboard` (`arena_dashboard.cli:main`), with the commands `serve` and `graph-export`. A bare run directory serves one run.

Example:

	uv run arena-dashboard serve RUN_ID --port 8765

`arena-dashboard serve RUN_ID... | --match GLOB` serves several runs as a hub. `arena-dashboard graph-export RUN_ID` writes one self-contained HTML file.

Reads, never writes: `ledger.jsonl`, `cost-ledger.jsonl`, `control.jsonl`, `run-config.json`, `submission.json`, `summary.json` and `proofs/` of a run directory. It also reads `~/.pi/agent/langfuse.json` for trace links, and `--no-langfuse` turns that off.

Core API it reads: `arena.campaign` (`run_dir`, `events`, `state`, `proof_eligibility`), `arena.graph.Graph`, `arena.run_control`, `arena.routes`, `arena.orchestration`, `arena.spend` and `arena.scoring.reference`. It also uses the addon `arena_legacy_runs` (`summary`, `replay`) for old-run views.

`best`, `leading_unverified` and `checking` come from `campaign.state(run_id)`, because the core no longer writes `state.json`. `arena_dashboard/live.py` is the old terminal board and nothing calls it.
