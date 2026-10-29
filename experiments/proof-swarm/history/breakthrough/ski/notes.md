# SKI parallelReduction_diamond (opus)
Best: opus-best.lean = 130 tok / 342 hb (arena-check eval), proxy ~81.11 (was 133/343, 80.84).
Change: in the I/K block, the final `all_goals assumption` never runs (the linter says so:
"'all_goals assumption' tactic does nothing"), and only one goal is left for `all_goals constructor`.
Closer is now `constructor / constructor / any_goals assumption / constructor`.
Run the linter on every candidate; arena-check prints the warnings.

hb profile (from complete proofs; sorry adds a fixed cost, so it skews the numbers):
intro+induction ~20, `use` ~5, the 4 `cases g` ~190 (36/43/51/66 for I/K/S/par; ~12 hb per surviving branch),
par.par ~17, inversion lemmas ~6-9 per goal, and the rest is closers.
match is 3x the cost of cases. induction g is cheap (10) but needs variable indices.

Measured alternatives (tok/hb, local). Each one lands at about the exchange rate, so the proxy does not move:
- case' merge + one shared closer (econstructor, repeat' constructor): 119/438. Each failed constructor costs about 10 hb.
- the same with `all_goals constructor / any_goals constructor`: 121/413
- I/K closer merged into the final block via `try any_goals assumption`: 128/365
- `cases I_irreducible _ ‹_›` instead of `obtain rfl :=`: -2 tok, +7 hb (tie)
- `repeat' apply ParallelReduction.par` in the S block: -2 tok, +8 hb (tie)
- refine/exact anonymous-constructor closers: cost more hb than constructor sequences (+28)
- try-first inversion run on all goals: +143 hb
Why it is stuck: 14 goals after cases. Any tactic that runs on every goal costs about the same hb as
the tokens it saves. The only large lever is the cost of `cases`, and no cheaper eliminator was found.
