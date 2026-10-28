# v9 flags removed from `arena run` in T01

Run search: `runs/**/run-config.json` (215 files), which records `skill` and the compaction thresholds but not argv.

| flag | what it did | runs that used it | verdict |
|---|---|---|---|
| `--no-golf` | Compatibility flag; post-run golf was already disabled for every run, so it changed nothing | none found (no-op, not recorded) | removed in T01: no-op |
| `--prompt-file` | Appended a file's text to the kickoff packet as "Additional instructions" | none found (not recorded in run-config) | removed in T01: unused |
| `--no-skill` | Left the arena-lean skill out of the system prompt and recorded `skill: null` | none found (0 of 215 run-configs have `skill: null`) | removed in T01: unused; skill is always on. The `skill` factor of the experiment matrix went with it |
| `--compact-at-tokens` | Overrode the model's `compaction.at_tokens` from `models.yaml` | not recoverable: 208 run-configs record `compact_at_tokens`, but it is the default value unless overridden | removed in T01: the thresholds now come only from `models.yaml`; tests that needed an early threshold patch the model config in the child process |
| `--compact-keep-tokens` | Overrode the model's `compaction.keep_recent_tokens` | not recoverable, as above | removed in T01: as `--compact-at-tokens` |
| `--golf` | Polishing session from a best proof (needs `--seed-proof`): golf team and worker packets, golf start section with the seeded proof, run-config `golf` | three runs on Core.InitsUpdatesComm, all from the same seed runs/pi-budget/golf-seeds/Core.InitsUpdatesComm.lean: golf-ds-01 (DS+DS, $0.52, interrupted, best #28 63 tok 174 HB proxy 89.26), golf-ds-02-cards (DS+DS with cards, $1.00 limit, best #14 64 tok 175 HB proxy 89.10), golf-sol-01 (Sol+Luna with cards, $1.01 limit, best #17 64 tok 173 HB proxy 89.12) | removed in T02: owner decision no golf, no seeding; Sol cost about 2x DS for no gain and cards did not help |
| `--workers` | Worker session count (1 to 3) of a `--golf` run; refused without `--golf` | the same three golf runs (run-config `workers`) | removed in T02 with `--golf`: golf-only |
| `arena golf` | Mechanical golf pass over a run's proofs | the three golf runs above are the agent-mode runs; no separate record | removed in T02 (code deleted before the flag): no golf in the final harness |

## Removed in T03: seeding, campaign baselines and the fallback model

Run search: `run-config.json` files under `runs/` (seed keys) and `campaign.json` settings (campaign keys); argv is not recorded, so `--submission-cold` is not recoverable.

| flag | what it did | runs that used it | verdict |
|---|---|---|---|
| `--seed-run` | Started a new run from an ended run's graph and history, with a prior-work section in the first prompt | 2 run-configs: v8a-CallElimCorrect.extractedOldExprInVars-deepseek-v4.1-flash-r1-s1, v8a-FieldSpecification.WickAlgebra.-_timeOrd-deepseek-v4.1-flash-r1-s1 (usage-limit fallback runs) | removed in T03: owner rule, runs start from scratch |
| `--seed-proof` | Started a run from a given proof file instead of the reference proof | 13 run-configs, e.g. golf-ds-01, v8live-sol-SKI-1, v8b-CallElimCorrect.extractedOldExprInVars-gpt-6.1-sol-r1 | removed in T03: owner rule, runs start from scratch |
| `--seed-proofs` (campaign) | Seeded each row's runs from that row's proof in a directory's `submission.jsonl` | campaign.json of v8b-campaign, v8c-campaign (settings `seed_proofs`) | removed in T03: owner rule, runs start from scratch |
| `--baseline` (campaign) | Ordered rows by headroom against a baseline submission and built the next submission after the campaign | campaign.json of v8-campaign, v8a-campaign, v8b-campaign (settings `baseline`) | removed in T03: owner rule, runs start from scratch |
| `--submission-cold` | Re-compiled changed rows cold before writing the campaign's submission | none found (not recorded) | removed in T03: owner rule, runs start from scratch |
| `--fallback-model` (campaign) | Ran a subscription model's row on another model when its usage window was spent, continuing from the stopped run's graph | campaign.json of v8-campaign, v8a-campaign, v8b-campaign (settings `fallback_model`) | removed in T03: rerunning a row on another model from the old graph is a hidden second path |
| `--codex-max-pct` (campaign) | Usage percent at which a Codex row moved to the fallback model (default 90) | the same campaigns (settings `codex_max_pct`) | removed in T03: rerunning a row on another model from the old graph is a hidden second path |

`--fallback-limit-usd` (the fallback run's own limit) went with `--fallback-model`.
