# How to add a model

Every per-model fact lives in `models.yaml`. Code does not hold prices, limits, or provider names.

1. Open `models.yaml`. If the model's provider is not built into Pi, add it under `providers:` with `base_url`, `api`, and `api_key_env`. Put the key in `.env` under that variable name. If Pi already has the provider, list it in `builtin_providers:` or set `provider:` on the model.
2. Add an entry under `models:`. Set at least `price` (USD per million tokens: `input`, `output`, `cache_read`, `cache_write`), `context_window`, `max_tokens`, `request_output_tokens`, and `compaction` (`at_tokens` and `keep_recent_tokens`). For a model behind a custom provider, also set `id`, `name`, and `reasoning`. Copy the nearest entry, such as `deepseek-v4.1-flash-or`, and change the values.
3. If the provider bills more in some hours, add a `peak:` line as the DeepSeek entry does.
4. Point a profile at the model. Under `profiles:`, set `orchestrator` or `worker` to the new entry name. A profile names exactly these two roles. To add a profile, add a line there and add the name to the choices that `arena run --help` lists.
5. Check the file.

```sh
uv run arena doctor
```

`doctor` compares your prices with Pi's catalog and reports a mismatch.

6. Run one cheap row on the fake provider, then one real row with a low limit. Never raise `spend_limit_usd` for a trial. Use `--limit-usd`.

```sh
uv run arena run --profile openrouter --theorem Core.InitsUpdatesComm --run-id trial-1 --agent-dir ~/.pi/agent --limit-usd 0.1 --dry-run
```

`--dry-run` validates the model, the session, and the limit, and starts nothing.

The single `spend_limit_usd` covers both models together. Do not add per-model caps.
