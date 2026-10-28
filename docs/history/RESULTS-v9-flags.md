# v9 flags removed from `arena run` in T01

Run search: `runs/**/run-config.json` (215 files), which records `skill` and the compaction thresholds but not argv.

| flag | what it did | runs that used it | verdict |
|---|---|---|---|
| `--no-golf` | Compatibility flag; post-run golf was already disabled for every run, so it changed nothing | none found (no-op, not recorded) | removed in T01: no-op |
| `--prompt-file` | Appended a file's text to the kickoff packet as "Additional instructions" | none found (not recorded in run-config) | removed in T01: unused |
| `--no-skill` | Left the arena-lean skill out of the system prompt and recorded `skill: null` | none found (0 of 215 run-configs have `skill: null`) | removed in T01: unused; skill is always on. The `skill` factor of the experiment matrix went with it |
| `--compact-at-tokens` | Overrode the model's `compaction.at_tokens` from `models.yaml` | not recoverable: 208 run-configs record `compact_at_tokens`, but it is the default value unless overridden | removed in T01: the thresholds now come only from `models.yaml`; tests that needed an early threshold patch the model config in the child process |
| `--compact-keep-tokens` | Overrode the model's `compaction.keep_recent_tokens` | not recoverable, as above | removed in T01: as `--compact-at-tokens` |
