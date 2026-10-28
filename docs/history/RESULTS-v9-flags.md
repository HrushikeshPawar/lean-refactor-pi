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
