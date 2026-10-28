# arena-check

Operator checks kept out of the harness.

Entry point: `arena-check` (`arena_check.cli:main`), with the commands `certify`, `check`, `eval`, `smoke` and `text`.

Example:

	uv run arena-check text budget

`text budget` prints the word-count table of the agent-facing templates, and `text render` renders one template. `certify` runs each provisioned row's reference proof through fast and full evaluation and checks the token count and the heartbeats (within `--tolerance`) against the published figures. `eval NAME PROOF_FILE` evaluates one proof in `fast` or `full` mode. `check` is a wrapper around the upstream checker script, taking a proof name, a temp file, a task directory and the checker path. `smoke` needs a source checkout, because it uses `tests/pi_support.py`. `tool_schema.py` builds the tool documentation that `text` renders.

Core API it reads: `arena.engine` (`evaluate`, `problem`, `benchmark_path`), `arena.environments`, `arena.forbidden`, `arena.text`, `arena.campaign`, `arena.context`, `arena.scoring`, `arena.skill` and `arena.cli.run.SYSTEM_PROMPT`.
