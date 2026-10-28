# How to run a campaign

A campaign runs one `arena run` for each benchmark row and replicate, and writes a report when it ends. Run it only after the setup in the top-level README is done: `arena provision --primary` and `arena bench check` both pass.

## Preview the plan

Pass `--dry-run` to print the runs and the planned spend without starting any.

```sh
uv run arena campaign --prefix final --profile openrouter --agent-dir ~/.pi/agent --rows ROW1,ROW2 --replicates 1 --dry-run
```

The first line of the output gives the run count and the planned spend at the limit of each run. Run IDs have the form `PREFIX-ROW-MODEL-rN`.

## Start the campaign

Drop `--dry-run`. Pick the profile that matches your credentials.

```sh
uv run arena campaign --prefix final --profile subscription --agent-dir ~/.pi/agent --rows ROW1,ROW2 --replicates 1
```

Rows are benchmark names from `benchmark/original/warmup.jsonl`, separated by commas, or from the file named in `[tool.arena] benchmark` in `pyproject.toml`. Give exactly one of `--agent-dir PATH` and `--lanes FILE`. `--agent-dir` is the Pi agent directory that holds the login. For `--lanes`, see [Run on several accounts](run-on-several-accounts.md).

## Choose the options

- `--replicates N` sets the runs per row. The default is 3.
- `--limit-usd X` lowers the spend limit of each run. It cannot go above `spend_limit_usd` in `models.yaml`, which is 2.5.
- `--jobs N` runs N runs at once on one agent dir. It does not combine with `--lanes`.
- `--min-free-gb X` stops the campaign from starting a run when free disk is below X. The default is 8.
- `--prewarm-minutes X` opens the next row's Lean early.
- `--json` prints the report as JSON.

## Resume a campaign

If a run stopped on a usage limit or the machine restarted, pass the run IDs to `--resume`. The campaign reads rows and profile from those runs, so omit `--rows` and `--profile`.

```sh
uv run arena campaign --prefix final --agent-dir ~/.pi/agent --resume RUN_ID_1 RUN_ID_2
```

## Find the results

Runs and caches live under `runs/`. Set `ARENA_RUNS_ROOT` to move them. Each run has a directory with `run-config.json`, `cost.json`, and `ledger.jsonl`. To watch a live run, serve its directory with `arena-dashboard serve`.

```sh
uv run arena-dashboard serve RUN_ID
```
