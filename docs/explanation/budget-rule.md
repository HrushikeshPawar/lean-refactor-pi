# About the budget rule

A run has one budget, a total of 2.5 dollars. This page explains how the harness counts it and why it refuses to do anything cleverer.

## The rule

`models.yaml` sets `spend_limit_usd: 2.5`. That value is both the default limit of a run and the most `--limit-usd` may ask for. `arena run` refuses a limit above it, and `run_threshold` takes the smaller of the run's own limit and the file's ceiling, so a hand-edited `run-config.json` cannot raise it.

After every model call, the Pi extension adds the call's actual cost to the run total. Pi reports that cost as `usage.cost.total`, priced from the model's entry in `models.yaml`. When the total reaches the limit, the extension stops the run. The code in `packages/arena-pi/extensions/spend.ts` is a few lines, because the rule has no other parts.

The call that crosses the limit can overshoot it. The harness accepts that and reports it, for example "Spend overshot the limit by 0.01 on the last call".

## What the rule leaves out

- **No estimates and no reservations.** The harness does not predict what the next call will cost and does not hold money back for it. An estimate that is wrong either wastes budget or stops a run early, and the harness has no way to learn which. An actual cost has no such error.
- **No per-actor caps.** Sol, the workers, the merge jobs and compaction summaries all draw from the same total. Workers read the shared total, so any actor's call can be the one that reaches the limit. Splitting the budget would strand money in the idle share, and which share goes idle changes from row to row. The ledger records spend by actor, but only for reading.
- **No per-island caps.** An island that finds gains should keep going, and the orchestrator decides which job to cancel.

## Counting

The total is the sum of `settle` rows in `cost-ledger.jsonl`. A resumed run restarts at that sum. Pi also writes every message, compaction and branch summary into its own session files. `arena/spend.py` sums those as a cross-check, and the recorded spend is never below the session total, so a call the ledger lost cannot lower it. The difference is reported as `gap_usd`.

A call with unknown usage is incomplete accounting and not a zero charge. The run records the unknown request and `cost.json` says `accounting: unknown`.

Before a real run, `arena run` compares Pi's catalog prices with `models.yaml`. If they differ, it refuses to start and says the spend stop would be wrong.

## Peak pricing

OpenCode Go bills DeepSeek at twice the listed price during two UTC windows on weekdays, 01:00 to 04:00 and 06:00 to 10:00. The same windows apply to DeepSeek through OpenRouter. The model entry carries a `peak` block with a multiplier of 2, the weekdays and the windows.

At settlement, the extension checks the time the call was sent. If it falls in a window, every cost component of the call is multiplied by the multiplier before it is added to the total. Runs continue through a window. The harness does not wait or refuse to start, because a peak call is a real cost and the total already reflects it. The Python side has a matching `arena.models.in_peak`.

Sol on the `subscription` profile is not billed per token. The run still counts it at the catalog list price, so a subscription run and a paid run have comparable totals and the same limit.

## Why one number

The competition's closed track allows 3 dollars per problem, and the operator set the harness limit at 2.5. The 0.5 difference leaves room under the track cap for the last-call overshoot. `arena submit` sums the spend of every contributing run per row, compares it with its own ceiling of 3 dollars, and reports a row that exceeds it.
