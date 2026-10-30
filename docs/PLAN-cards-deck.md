# Plan: a smaller, stronger card deck (2026-10-29)

## Why
reh5 audit: 78 cards, 5-11 reach anyone per run, and the moves that land are a few structural ones
(S76 choose+subst, S78 shared branch bodies, S62 subst). Two thirds of the deck is "low" confidence and
40 cards record an "unknown" token effect. Many cards are trims workers already make unprompted.

## Target
About 25 cards:
- ~15 structural cards, each with a `proof_signal` (measured shape that fires it) and a measured effect.
- ~5 closer cards (which tactic closes which goal shape, and at what heartbeat cost).
- ~5 trim summaries that fold today's micro-trim cards together.
No card's code may echo a benchmark theorem (statement shape or names); cards may name induction, recursion, etc.

## Grouping of today's deck
- Structural, keep and sharpen: S01-S06 (helpers and haves), S20, S26, S28, S29, S43, S53, S54, S57, S62,
  S66, S68, S69, S70-S78.
- Closer choice, fold into ~5: S08-S13, S33, S34, S39, S40, S46-S48, S59, S64, S67.
- Micro-trims, fold into ~5 summaries: S14, S16-S19, S21-S25, S27, S30-S32, S35, S36, S41, S42, S44, S49-S52,
  S55, S56, S58, S60, S61, S63, S65.

## Steps
1. Collect evidence: run `experiments/strategy-bank/card_effect.py` on every run that has `card_shown` rows (from the next run on).
   A card that is shown and never used across 3+ runs is a candidate to fold or drop.
2. Measure effects: compile each card's before and after on the primary toolchain with the profiler (card
   examples only, never benchmark proofs); write tokens and heartbeats into `effect`, and set confidence from
   how stable the result is.
3. Fold: write the closer and trim summary cards; keep each original's best example; delete the folded cards.
4. Signals: give every structural card a `proof_signal` from `arena/proof_signals.py`; a card without one
   must earn its place through the fallback ranking.
5. Check: offline pick table on the latest best of all 15 theorems (each theorem gets a relevant card), then
   one SKI run and one non-SKI run, then `card_effect.py` on both.
6. S07 (simp-to-simp-only) and S31 (calc-to-trans) were dropped on 2026-10-30 (no measured effect); the deck is 18 cards.

## Not doing
No benchmark-specific examples, no automatic application of cards, no closer sweeps.
