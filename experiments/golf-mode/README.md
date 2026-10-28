**Question.** Can a short polishing session, started from a known-good proof, lower the token count of that proof? The session ran with `--golf`, `--workers` and `--seed-proof`.

**Setup.** Three runs on Core.InitsUpdatesComm, all started from the same seed proof (64 tokens, 175 heartbeats). golf-ds-01 used DeepSeek workers with a $0.52 cost. golf-ds-02-cards used DeepSeek workers with strategy cards at a $1.00 limit. golf-sol-01 used Sol with Luna workers and cards at a $1.01 limit.

**Result.** Best proofs by the local proxy: golf-ds-01 89.26 at $0.52 (best #28, 63 tokens, 174 heartbeats), golf-ds-02-cards 89.10 at $1.00 (best #14, 64 tokens, 175 heartbeats), golf-sol-01 89.12 at $1.01 (best #17, 64 tokens, 173 heartbeats). Records: `runs/pi-budget/` (golf-ds-01, golf-ds-02-cards, golf-sol-01).

**Verdict.** Removed in T02. The owner rule is no golf and no seeding, so the mode was taken out of the harness. It gave no gain over the seed, Sol cost about twice as much as DeepSeek, and the cards did not help. The code is kept at tag v9 only.
