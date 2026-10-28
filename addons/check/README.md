# arena-check

Operator checks kept out of the harness. Entry point: `uv run arena-check` (`arena_check.cli:main`).

Commands: `certify`, `check`, `eval`, `smoke` and `text` (render, budget).
`tool_schema` builds the tool documentation that `text` renders.

Reads these core APIs: `arena.engine` (evaluate, problem, benchmark_path), `arena.environments`,
`arena.forbidden`, `arena.text`, `arena.campaign`, and `arena.cli.run.SYSTEM_PROMPT`.
`smoke` needs a source checkout (`tests/pi_support.py`).
