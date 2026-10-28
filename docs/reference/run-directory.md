# Run directory

`arena run` writes each run to a directory under `ARENA_RUNS_ROOT`, named by `--run-id`. This page lists the files that a run produces and the key fields of each. A reader refuses a directory whose `run-config.json` lacks the current schema stamp.

## Files

| Path | Writer | Content |
| --- | --- | --- |
| `run-config.json` | `campaign.init` | Run configuration. First file written. |
| `packet.txt` | `campaign.init` | The kickoff packet as sent. |
| `ledger.jsonl` | Python | Proof events: candidates, evaluations, jobs, phases. |
| `control.jsonl` | `run_control.py` | Operation receipts, spend settlements, and run stops. The authority for cost. |
| `cost-ledger.jsonl` | Pi extension | One row per provider request settlement, plus control rows. |
| `trace-journal.jsonl` | Pi extension | Requests, responses, tool calls, and tool results. |
| `cost.json` | `run_control.py` | Projection of `control.jsonl`: totals and stop state. Rewritten after each change. |
| `submission.json` | `campaign.py` | The run's answer after cold verification. |
| `submission.lean` | `campaign.py` | The submitted proof. Absent when no candidate passed. |
| `result.json` | `arena/result.py` | Final record written when the run ends. |
| `scratch/project/` | `campaign.init` | Shadow copy of the workspace, with `.lake` linked. |
| `session/*.jsonl` | Pi | Pi's own session files. `arena/spend.py` also sums them. |
| `lean-session.log` | Lean session | Log of the run's Lean session. |

All JSONL files are append-only. Writers take an exclusive `flock` and call `fsync` after each row.

## run-config.json

`run_schema` is `"v10"` (`arena/run_dir.py` `RUN_SCHEMA`). `open_run` raises `RunSchemaError` for any other value or for an unreadable file.

| Field | Type | Meaning |
| --- | --- | --- |
| `run_schema` | string | Schema stamp. |
| `theorem` | string | Benchmark row name. |
| `profile` | string | Profile from `models.yaml`. |
| `model` | string | Orchestrator model entry. |
| `pi_model` | string | The `provider/id` that Pi selects. |
| `worker_model` | string | Worker model entry. |
| `limit_usd` | number | Run spend limit. Must be positive. `run_threshold` returns the lesser of it and `spend_limit_usd`. |
| `packet_sha256` | string | Hash of `packet.txt`. |
| `thinking` | string | Reasoning level. |
| `cards` | boolean | Whether `--cards` was set. |
| `code_mode` | string | One of `off`, `sol`, `workers`, `all`. |
| `skill` | object | Skill text identity, when recorded. |
| `code` | object | Code identity (commit), when recorded. |

## ledger.jsonl

One JSON object per line. Every row has `ts` (seconds since the epoch) and `kind`. When a row is written inside a tool call, it also has `tool_call_id`, `request_id`, and `turn`, taken from the environment. A row's own keys win over the environment.

Rows written inside a committed operation add this envelope: `schema_version`, `event_id`, `event_seq` (a counter that rises by one per row), `operation_id`, `run_id`, `actor_id`, `session_id`, and, when present, `job_id` and `activation_id`.

The first row has `kind: "init"` and carries `run_schema`, `theorem`, `version`, `commit`, `versions`, and `packet_sha256`.

Row kinds written by `arena/campaign.py`, `arena/orchestration.py`, and `arena/run_control.py` include:

- Proof work: `candidate`, `candidate_submission`, `candidate_unsubmitted`, `evaluation`, `evaluation_request`, `evaluation_span`, `cold_verification`, `verification`, `proof`, `proof_selection`, `probe`, `scratch`, `read`, `search`, `focus`, `current`, `edge`, `route`, `derivation`, `assembly`, `salvage`.
- Orchestration: `delegate`, `job`, `job_queued`, `dispatch`, `cancel`, `wait`, `wait_end`, `closing_drain`, `delivered_reply`, `card`, `stall`.
- Run lifecycle: `phase`, `run_state`, `run_generation`, `submission_outcome`.
- Analysis records: `attempt`, `experiment`, `observation`, `strategy`, `repeat`, `ambiguous`, `profile`, `profile_error`, `step_goals`.

## control.jsonl

Each row has `schema_version` (`"v10"`), `kind`, and usually `event_id`. A repeated `operation_id` with the same `argument_digest` returns its earlier receipt. The same id with a different digest is `operation_conflict` and writes nothing.

| `kind` | Key fields |
| --- | --- |
| `operation_intent` | `operation_id`, `run_id`, `actor_id`, `session_id`, `operation_kind`, `argument_digest`. Written before the operation runs. |
| `operation_receipt` | `operation_id`, `status` (`committed` or `aborted`), `event_seq` (the ledger sequence numbers written), `event_seq_end`, `evidence_refs`. An intent with no later receipt is aborted on the next read. |
| `provider_request` | `request_id`, `status` (`prepared`), `argument_digest`, `lineage_of`. |
| `dispatch_intent`, `dispatch` | `operation_id`, `status`, `sent`. Record a job dispatch, including an uncertain one. |
| `settlement` | `settlement_id`, `covered_request_ids`, `state`, `counted_amount`, `reported_amount`, `usage`, `irreconcilable`. |
| `accounting_failure` | `category` (`accounting_unknown`), `settlement_id`, `covered_request_ids`. |
| `run_stop` | `reason` (`spend_threshold` or an operator or health reason). `spend_threshold` also has `total` and `threshold`. |

Evidence references in a receipt have `byte_start`, `byte_end`, `sha256`, and `record` (`ledger.jsonl` or `control.jsonl`), so a reader can check the exact bytes of a row.

## cost-ledger.jsonl

Written by the Pi extension. Every row has `ts` in milliseconds and `kind`, and carries `turn` and `request_id` when known.

| `kind` | Key fields |
| --- | --- |
| `settle` | `id`, `usd`, `usage_known`, `spent_usd`, `limit_usd`, `peak_multiplier` (when the model has peak pricing), `covered_request_ids`, `actor_id`, `session_id`, `job_id`, `shared_authority` (`control.jsonl`), `tokens` (`input`, `output`, `cache_read`, `cache_write`), `ledger_components_usd` (`input`, `output`, `cacheRead`, `cacheWrite`). |
| `control` | `continuations`, `plateau`, `no_work_turns`, `error_streak`, `progress`, `stop` (for example `limit_reached`), `outage_started_at`, `outage_attempt`, `spent_at_best_change`. |
| `cache_alarm` | `id`, `reason` (`uncached_input` or a cache write with no read), counts. |
| `accounting_failure` | `id`, `usage`, `covered_request_ids`. |
| `compaction_failed`, `compaction_skipped` | `reason` on a skip. |

Spend is the sum of actual settled costs. `control.jsonl` is the shared authority when several actors run: each settle row's `spent_usd` follows the shared total.

## trace-journal.jsonl

Written by the Pi extension with mode 0600. `arena/traces.py` `read_journal` restores the stored deltas and checks each hash.

| `kind` | Key fields |
| --- | --- |
| `request` | `id`, `run_id`, `retry_of`, `model`, `blobs` (stored `system`, `skill`, `tools`, `packet` texts), `post_hook`, `post_hook_sha256`, `post_hook_encoding` (`text` or `delta`), `post_hook_prefix`, `post_hook_suffix`. |
| `http_response` | `id`, `status`. |
| `response` | `id`, `content`, `text`, `stop_reason`, `response_id`, `response_model`, `error_message`, `settled_usd`. |
| `stream_idle` | `id`, `idle_s`. |
| `tool_call`, `tool_result` | `id`, `tool_call_id`, tool name, arguments, result. |
| `code_mode_call` | `parent`, `id`, `tool`, `arguments`, `ok`, `text`. |
| `context_message` | `id`, `kinds`, `content`. |
| `compaction_repair` | `null_tool_arguments`. |
| `session_cost_metadata` | `session_id` and Pi's session cost data. |

A `delta` row stores only the bytes between the prefix and suffix that it shares with the previous row of its chain. A full row (`text`) is written first and again every 25 rows.

## cost.json

`run_control.read_state` rewrites it from `control.jsonl`. Fields: `theorem`, `model`, `spent_usd`, `limit_usd`, `accounting` (`known` or `unknown`), `unknown_requests`, `accounting_failures`, `stopped`, `stop_reason`, `by_actor`, `by_job`, `projection_of` (`control.jsonl`).

## submission.json

Written when the run settles its answer. With a certified candidate: `ok`, `candidate` (such as `#3`), `proof_id`, `tokens`, `heartbeats`, `proxy`, `proof_file` (`submission.lean`), `verified_by` (`cold compile`). After a confirmed cold compile it also has `session_heartbeats` and `session_proxy`. It may have `rejected_on_cold` and `pending_checks`. With no certified candidate it has `reason` and the original proof stands.

## result.json

`arena/result.py` `build_result` writes it when the run ends. `write_result` writes the file and `read_result` returns it, or `None` when it is missing.

| Field | Meaning |
| --- | --- |
| `run_schema` | `"v10"`. |
| `theorem` | Benchmark row name. |
| `stop_reason` | The runner's reason (`interrupted`, `lean_unhealthy`) when given, else the control ledger's, else `model_stopped`. |
| `spent_usd` | Total settled spend. |
| `limit_usd` | The run's spend threshold. |
| `best` | `null`, or an object with `candidate`, `proof_id`, `score` (the proxy), `tokens`, `heartbeats`. |
| `submission` | Path of `submission.lean` when a best candidate exists and the file does. Otherwise `null`. |
