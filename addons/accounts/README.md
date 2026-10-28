# arena-accounts

Quota, lane files and resume of usage-limited runs across Pi agent dirs (OpenCode Go and Codex accounts).

- Copy `accounts.yaml.example` to `accounts.yaml` (git-ignored); pass `--config` for another path.
- `uv run accounts status` shows 5-hour, weekly and monthly use. OpenCode Go use is billed USD from run cost ledgers (`models.yaml` peak 2x applied); Codex use is read via `codex_limits.py`.
- `uv run accounts lanes --out FILE` writes `[{name, agent_dir}]` for accounts with headroom.
- `uv run accounts resume-stopped` lists runs with `stop_reason: usage_limit` and prints the `arena campaign --resume ... --lanes ...` command.
- A run maps to an account by `agent_dir` in its `run-config.json`, else `run_accounts` in the config.
- Tests: `tests/`. No secret is read or printed.
