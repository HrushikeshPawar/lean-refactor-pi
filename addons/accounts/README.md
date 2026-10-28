# arena-accounts

Quota, lane files and resume of usage-limited runs across Pi agent directories (OpenCode Go and Codex accounts).

Entry point: `accounts` (`arena_accounts.cli:main`), with the commands `status`, `lanes` and `resume-stopped`.

Example:

	uv run accounts status

1. Copy `accounts.yaml.example` to `accounts.yaml`, which git ignores. Pass `--config` for another path.
2. `accounts status` shows 5-hour, weekly and monthly use. OpenCode Go use is billed USD from run cost ledgers, with the `models.yaml` peak multiplier applied. Codex use is read through `codex_limits.py`.
3. `accounts lanes --out FILE` writes `[{name, agent_dir}]` for the accounts with headroom. Pass the file to `arena campaign --lanes`.
4. `accounts resume-stopped` lists runs with `stop_reason: usage_limit` and prints the `arena campaign --resume ... --lanes ...` command.

A run maps to an account by `agent_dir` in its `run-config.json`, else by `run_accounts` in the config. The addon reads no secret and prints none.

Core API it reads: `arena.models` (peak pricing), `arena.spend` and `arena.engine`.

Tests are in `tests/`.
