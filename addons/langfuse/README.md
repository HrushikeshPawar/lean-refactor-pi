# arena-langfuse

Langfuse tracing for Arena runs: a Pi extension, the trace join and judge, and a preflight receipt. The core knows nothing of Langfuse. A run without the extension traces nowhere, and the local `trace-journal.jsonl` is always written.

Entry point: `arena-langfuse` (`arena_langfuse.cli:main`), with the commands `preflight` and `plugin`.

Example:

	uv run arena-langfuse plugin

`plugin` checks the installed Langfuse Pi plugin against the vendored patch, and `plugin --apply` patches an unpatched 0.1.2. `preflight` sends one real traced request per profile's orchestrator model, reads it back from Langfuse, and writes the receipt.

Run with tracing: `uv run arena run --pi-extension addons/langfuse/extension ...`. `arena campaign` accepts the same flag. This needs `~/.pi/agent/langfuse.json` and the patched plugin in `extension/patches/`.

Core API it reads: `arena.traces` (`read_journal`, `expand_journal`, `JournalError`), `arena.models`, and the `--pi-extension` hook of `arena run`.

Code: `arena_langfuse/join.py` (Observations API, `judge`), `plugin.py`, `receipt.py`, `preflight.py`. Tests are in `addons/langfuse/tests/`, and live checks need `ARENA_LIVE_LANGFUSE=1`.
