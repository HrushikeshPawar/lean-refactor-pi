# Task: shorten a Lean 4 proof

Row: `Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema`
Your directory: `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm/em` (work ONLY here; never edit files outside it).

## Goal
Shorten the proof's token count without raising heartbeats (hb) much. Files in your directory:
- `proof.lean`: the current proof (statement plus proof), the baseline.
- `best.lean`: your best passing version so far (starts as a copy of proof.lean).
- No notes from earlier attempts exist for this row.

## Scoring
Your row score is the mean of token-reduction % and hb-reduction % versus the reference. Exchange rates for this row:
`{'points_per_token': 0.024, 'points_per_100_heartbeats': 0.124, 'points_per_lost_version': 33.33, 'heartbeats_per_token': 19.7, 'tokens_per_lost_version': 1372, 'reference_tokens': 1372, 'reference_heartbeats': 26970, 'versions': 1}`
So each token saved is worth `points_per_token` points and each 100 hb saved `points_per_100_heartbeats` points. Lower is better on both; a candidate that saves tokens but costs many hb can lose points.

## Token-counter rules
- One token per identifier of any length (dotted names count 1).
- Each punctuation character counts 1; `:=`, `=>`, `<;>`, `?_`, `..` each count 1.
- Whitespace and comments are free.
- Only text after the theorem's first `:=` counts (the statement is free).

## Submission rules
- Submit the statement plus proof only. No helper defs, macros, or notations. No `sorry`, `axiom`, `native_decide`.
- `have`, `where`, `let rec` are allowed but their tokens are counted.
- Keep the statement exactly as in proof.lean.

## Method
Think like a Lean expert redesigning the proof's shape: fewer goals, a better induction or ext principle, existing library lemmas, a stronger single call. Do not brute-force closer lists (no sweeps of `simp`/`grind`/`aesop` variants).

## Source context
The theorem lives in this Lean project file (read it and its neighbours for available lemmas, namespaces, and variables):
`/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/physlib-v4.32.0/Physlib/Electromagnetism/Dynamics/IsExtrema.lean`
Search the surrounding project directory (grep) for useful library lemmas.

## Compiling (the only way to check; use it for every check)
Write each candidate to its own file `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm/em/cand-N.lean` (N = 1, 2, ...), then run:
```
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi && flock /tmp/claude-1000/lean-compile-em.lock uv run arena-check eval 'Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema' /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm/em/cand-N.lean
```
Run it first on proof.lean to see the baseline tokens/hb. At most 30 compiles in total, so plan each candidate carefully. Do not run other Lean or arena commands, and do not edit anything in the repo.

## Bookkeeping
Whenever a candidate passes with a better score than best.lean (fewer tokens and not clearly worse hb, judged by the exchange rates above), overwrite `best.lean` with it and append a line to `log.md`: tokens, hb, proxy, idea. Stop when the compile budget is used or you have no promising idea left. Finish with a one-line summary.
