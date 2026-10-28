# arena-langfuse

Langfuse tracing for Arena runs: a Pi extension, the trace join/judge, and a preflight receipt.
Core knows nothing of Langfuse; a run without the extension traces nowhere (the local `trace-journal.jsonl` is always written).

- Run with it: `uv run arena run --pi-extension addons/langfuse/extension ...` (also on `arena campaign`).
- Needs `~/.pi/agent/langfuse.json` and the patched plugin 0.1.2 (`extension/patches/`).
- Entry point: `arena-langfuse preflight` (one traced request per model, writes the receipt) and `arena-langfuse plugin [--apply]`.
- Core APIs read: `arena.traces` (`read_journal`, `expand_journal`), `arena run --preflight`, `arena.engine.RUNS_ROOT`.
- Code: `arena_langfuse/join.py` (Observations API, `judge`), `plugin.py`, `receipt.py`, `preflight.py`.
- Tests: `addons/langfuse/tests/` (live checks need `ARENA_LIVE_LANGFUSE=1`).
