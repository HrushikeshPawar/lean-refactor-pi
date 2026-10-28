# arena-dashboard

Entry point: `uv run arena-dashboard runs/pi-budget/<run>` serves one run; `arena-dashboard serve <ids> | --match GLOB`
serves a hub; `arena-dashboard graph-export <run_id>` writes a static graph page.

Reads, never writes: `ledger.jsonl`, `cost-ledger.jsonl`, `control.jsonl`, `run-config.json`, `submission.json`,
`summary.json`, `proofs/` of a run directory, plus `~/.pi/agent/langfuse.json` for trace links.

Core APIs it calls: `arena.campaign` (`run_dir`, `events`, `state`, `proof_eligibility`), `arena.graph.Graph`,
`arena.run_control`, `arena.routes`, `arena.orchestration`, `arena.scoring.reference`, `arena_legacy_runs.summary`, `arena_legacy_runs.replay`.
`best`, `leading_unverified` and `checking` come from `campaign.state(run_id)`; the core no longer writes `state.json`.
`arena_dashboard/live.py` is the old terminal board, kept unused.
