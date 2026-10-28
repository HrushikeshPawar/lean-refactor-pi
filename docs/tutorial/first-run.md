# Your first run

In this tutorial you run the harness end to end without spending money. You start one run against a fake model provider, read its result files, and then print the plan of a campaign with `--dry-run`. No paid model is called at any step.

You need the setup from the top-level README: `uv sync`, `uv run arena fetch-official`, and a provisioned workspace for the row `Core.InitsUpdatesComm`. You also need `pi` on your PATH.

## 1. Check the setup

```sh
uv run arena doctor
```

Every row of the table shows `ok`. If one does not, fix it before you go on.

## 2. Make an empty agent directory

The fake run needs no login, so an empty directory is enough. Create one.

```sh
mkdir /tmp/first-run-agent
```

## 3. Write the fake model's script

The fake provider replies from a script. Each step is one reply. Write a script with one step. When the steps run out, the fake keeps answering with a short fixed text.

```sh
echo '[{"text": "Nothing to try."}]' > /tmp/first-run-script.json
```

## 4. Start the run

Give the run a low limit of $0.10. The fake provider reports made-up token counts, and the harness prices them like real ones.

```sh
OPENROUTER_API_KEY=offline ARENA_FAKE_SCRIPT=/tmp/first-run-script.json ARENA_FAKE_LOG=/tmp/first-run-requests.jsonl \
uv run arena run --profile openrouter --theorem Core.InitsUpdatesComm --run-id first-run \
  --limit-usd 0.1 --agent-dir /tmp/first-run-agent \
  --test-extension tests/fake_provider.ts --no-lean-session --plain
```

The first line says `Validated Core.InitsUpdatesComm with gpt-6.1-sol-or`. After that, Pi starts and the harness prints each cost line. The run takes a few minutes. It ends when the fake spend passes $0.10, because the harness stops every run at its spend limit.

## 5. Read the result

The run wrote its files under `runs/pi-budget/first-run/`. Open `result.json`.

```json
{
  "run_schema": "v10",
  "theorem": "Core.InitsUpdatesComm",
  "stop_reason": "spend_threshold",
  "spent_usd": 0.1002,
  "limit_usd": 0.1,
  "best": null,
  "submission": null
}
```

`stop_reason` is `spend_threshold`, which means the budget rule stopped the run. `best` is `null` because the fake model produced no proof. In `cost.json`, `by_actor` shows what each model spent. `ledger.jsonl` and `events.jsonl` hold the full record.

## 6. Print a campaign plan

A campaign wraps many runs. Ask for its plan, and nothing starts.

```sh
uv run arena campaign --prefix first --profile openrouter --agent-dir /tmp/first-run-agent --rows Core.InitsUpdatesComm,putnam_1964_a4 --replicates 2 --dry-run
```

You see a line like `4 runs (2 rows x 2 replicates, profile openrouter, 1 lane(s) at a time); limit $2.5 each; planned spend $10.00`, and then the `arena run` command for each run. A real campaign would start exactly these commands.

You now have a run result and a campaign plan. To start a real campaign, follow [How to run a campaign](../how-to/run-a-campaign.md).
