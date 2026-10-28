# Scoring

The local proxy score reproduces the organizer's per-theorem score. `arena/scoring.py` computes it. The organizer's own code, fetched into `vendor/` by `arena fetch-official`, supplies the reference denominators, the token counter, and the final per-problem formula.

## Per-theorem score

The score of one theorem is the mean of three percentages, rounded to two decimals:

```
score = round((length_reduction_pct + heartbeat_reduction_pct + compat_pct) / 3, 2)
```

| Axis | Formula |
| --- | --- |
| `length_reduction_pct` | `(reference_tokens - tokens) / reference_tokens * 100`, rounded to two decimals. |
| `heartbeat_reduction_pct` | `(reference_heartbeats - heartbeats) / reference_heartbeats * 100`, rounded to two decimals. |
| `compat_pct` | Proofs that compile, divided by the toolchains the theorem lists, times 100. A theorem that lists one toolchain has 100 when it compiles. |

A proof that does not compile on the primary toolchain scores 0 on all three axes. A theorem with no submission, a changed statement, or a forbidden construct also scores 0. A reduction is negative when the proof is longer or slower than the reference.

The reference proof scores `REFERENCE_SCORE`, 33.33: no reduction on either axis and full compatibility. The overall leaderboard score is the mean of the per-theorem scores over the whole benchmark. An unsubmitted theorem counts as 0.

## Reference denominators

`arena/scoring.py` `reference(name)` returns the published token count and heartbeat count of a row from the organizer's `benchmark` module (`original_length`, `original_heartbeats`). It raises `ValueError` when either is missing or zero.

## Exchange rates

Each axis carries one third of its percentage, so one unit of each axis is worth a fixed number of points per theorem. `exchange_rates(name, total_versions)` returns:

| Key | Value |
| --- | --- |
| `points_per_token` | `100 / reference_tokens / 3` |
| `points_per_100_heartbeats` | `100 / reference_heartbeats / 3 * 100` |
| `points_per_lost_version` | `100 / 3 / total_versions` |
| `heartbeats_per_token` | Heartbeats worth the same as one token. |
| `tokens_per_lost_version` | Tokens worth the same as one lost toolchain. |

The packet builder passes these to `agent-text/packet/scoring.md`.

## Tokens

The harness counts tokens with the organizer's `_proof_length` from the pinned `check_proof.py`, loaded by `arena/vendor.py`. The count applies to the text after the declaration's first top-level `:=`.

1. Remove comments and attributes.
2. Split each line into pieces. Letters, digits, `.`, `_`, and `'` stay in one piece. Every other nonspace character is its own piece. Spaces separate pieces.
3. Join these operators into one piece each: `:=`, `!=`, `&&`, `-.`, `->`, `←`, `..`, `...`, `::`, `:>`, `<;>`, `;;`, `==`, `||`, `=>`, `<=`, `>=`, `⁻¹`, `?_`.
4. Count the pieces. Spaces and line breaks add nothing. A tab counts 1.

An identifier or number counts 1 whatever its length. `exact foo` counts 2 tokens. `⟨a, b⟩` counts 5.

A theorem statement that itself contains `:=`, such as a `let` in the goal, would put part of the statement into the count. `engine._proof_length` replaces the statement with `theorem x : True` before counting, so the count matches the published denominators. A count of 10^9 or more means the utility could not parse the declaration, and the harness rejects the proof.

## Heartbeats

The harness measures heartbeats on one toolchain, the measurement version. `engine.measure_version` picks it: the entry for the row in `benchmark/derived/measure-versions.json` when that optional file names one, otherwise the newest listed toolchain.

For a measured compile, the harness inserts a wrapper before the declaration:

- The wrapper defines `arena_measure_heartbeats`, a command that elaborates the declaration with `set_option Elab.async false` and `set_option maxHeartbeats 0`.
- It reads `IO.getNumHeartbeats` before and after elaboration.
- It logs `ARENA_HEARTBEATS n`, where `n` is the difference divided by 1000.

`compile_version` parses that line. A compile that exits 0 but prints no `ARENA_HEARTBEATS` line fails with cause `measurement`. The wrapper's own lines are mapped out of diagnostics so the model sees only positions in its proof.

## Evaluation modes

`engine.evaluate(name, proof, mode)` accepts three modes.

| Mode | Heartbeats measured | Result |
| --- | --- | --- |
| `fast` | Yes. Stops at the first toolchain that fails. | `metrics` with `estimated_proxy` and `assumes_full_compat: true`. |
| `full` | Yes. Compiles every toolchain in `run_versions`. | `metrics` with `proxy` from the organizer's `problem_score`. |
| `probe` | No. `sorry` allowed. | Goals and `contains_sorry`. Never scored. |

`run_versions(row)` returns the measurement version alone, so a run compiles one toolchain in every mode. `compat_pct` is then 100 for a proof that compiles, which assumes that every other listed toolchain also compiles. `arena submit` compiles the other listed toolchains and computes the final `compat_pct`.

`metrics` returns, per axis, `value`, `reference`, `reduction_pct`, and `contribution` (the percentage divided by 3). It also returns `deltas.vs_reference` with the difference in tokens, heartbeats, and proxy against the reference proof.

## Failure causes

A failed compile has an `outcome` of `proof_error` or `inconclusive`. Only `proof_error` is final. The `cause` values:

| Cause | Meaning |
| --- | --- |
| `proof_error` | Lean reported an error inside the proof. |
| `worker_crash` | Lean exited with a code other than 0 or 1. |
| `measurement` | The heartbeat wrapper failed or printed nothing. |
| `resource_denial` | Lean ran out of memory or could not allocate. |
| `context` | An error outside the proof. |
| `timeout` | The check ran past `ARENA_LEAN_TIMEOUT`. |

Every cause except `proof_error` is marked retryable.

## Cold verification

Before it records a submission, the run recompiles the best candidate in a clean Lean process. When the cold compile confirms the candidate, `submission.json` carries the cold heartbeat count in `heartbeats` and the proxy recomputed from it in `proxy`. The in-session figures stay as `session_heartbeats` and `session_proxy`.
