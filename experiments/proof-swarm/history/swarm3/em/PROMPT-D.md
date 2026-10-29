# Task: shorten a Lean 4 proof

Row: `Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema`
Your directory: `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em` (work ONLY here; never edit files outside it).

## Goal
Shorten the proof's token count without raising heartbeats (hb) much. Files in your directory:
- `proof.lean`: the current proof (statement plus proof), the baseline.
- `best.lean`: the current best passing proof, shared by 4 lanes (round 1 got it to the current score). Other lanes update it.
- `ledger.md`: every attempt by every lane, rejections included (lane | cand | idea | tokens | hb | proxy | result).
- `prior-ledger.md`: the attempts of the previous swarm on this row. Do not repeat those ideas.
- `progress.jsonl`: machine-readable log of every event (compile, reject, diag, newbest) by every lane.
- `best.json`: score of best.lean.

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
Round 1 only trimmed tactics. Now go for structural gains. Think like a Lean expert redesigning the proof's shape: fewer goals, a better induction or ext principle, existing library lemmas, a stronger single call. Do not brute-force closer lists (no sweeps of `simp`/`grind`/`aesop` variants).

## Source context
The theorem lives in this Lean project file (read it and its neighbours for available lemmas, namespaces, and variables):
`/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/physlib-v4.32.0/Physlib/Electromagnetism/Dynamics/IsExtrema.lean`
Search the surrounding project directory (grep) for useful library lemmas.

## Your lane: D (Trims)
Tactic-level token and heartbeat polish. Round 1 already did this (322 -> 308 tokens); continue from the current best.lean with small edits only.
This is the TRIM lane: small edits are fine, and the 15% rule does not apply to you. Other lanes (A, B, C) do redesigns; do not duplicate them. Re-start your trims whenever best.lean changes.
Three other agents work on this same row in lanes A, B, C.

## Diagnostics (use them; they show where the cost is)
Before you design anything, run this on best.lean, FIRST:
```
python3 /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/kit/diag.py /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em/best.lean D
```
and run it again on any candidate after a structural change (about 1.5 min per call; it is not a score). It prints, in one call:
1. The 8 costliest tactic steps with line numbers (per-tactic heartbeat profile, exclusive of nested steps). The profile heartbeats are inflated about 29% by tracing: use them only to rank steps. The official heartbeat count comes ONLY from try.py.
2. The goal count after each proof line (^ marks lines where goals jump up, v where they drop). Lines where the goal count jumps are where a stronger single call or a better lemma may save goals.
3. All warnings and info messages: linter warnings (unused simp args, unnecessary simpa, unused tactic) and "Try this" suggestions. Use these directly: for example replace a `simp` by its `simp?` output when that is cheaper, and delete what a linter says does nothing.
Lane guidance: redesign lanes (A, B, C) should target the costliest steps and the lines where the goal count jumps. The trim lane (D) should apply linter warnings and `simp?` suggestions and re-run diag.py after each gain, since the hot steps change.
To see a `simp?` suggestion, write `simp?` in a scratch candidate file and run diag.py on it (it prints the "Try this" line); diag calls do not count against the compile cap.
Read progress.jsonl and ledger.md before each attempt.

## Rules of work
- Before every attempt, read `progress.jsonl`, `ledger.md` and `prior-ledger.md`, and do not repeat an idea already listed (by anyone). Also re-read `best.lean`.
- Build on the current best.lean, which other lanes update. Re-read it before each new candidate.
- Write each candidate to `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em/cand-D-N.lean` (N = 1, 2, ...). Never edit best.lean yourself.

## Compiling (the only way; never run arena-check, lake or lean directly)
```
python3 /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/kit/try.py /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em D /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/history/swarm3/em/cand-D-N.lean "<one-line idea>"
```
Every outcome, rejections included, is logged. It prints the proof's warnings when the checker reports any. It rejects normalized duplicates of anything anyone tried (exit 3), rejects too-close redesigns in lanes A-C (exit 4), caps you at 25 compiles (exit 5), compiles, appends to ledger.md, and updates best.lean itself (prints NEW BEST). If it prints STUCK, follow its instruction: read ledger.md, then pick an untried idea from your lane or restart from the current best.lean. Compile one candidate at a time. Do not edit anything else in the repo.

## Finish
Stop when you hit the cap or have no promising idea left. Finish with a one-line summary.
