# Task: prove a Lean 4 theorem from scratch, then make the proof short and fast

Theorem: `Cslib.SKI.parallelReduction_diamond`
Your directory: `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4` (work ONLY here; never edit files outside it).

## Files
- `statement.lean`: the theorem statement with `sorry`. Replace `sorry` with a proof. Keep the statement exactly as written.
- `context.lean`: the project file up to this theorem: its definitions, notation and every lemma proved before it. You may use all of them, plus anything in the project's dependencies.
- `ledger.md`, `progress.jsonl`: your own attempts (written by try.py). `best.lean` / `best.json`: your best passing proof so far (written by try.py).

## Do not look for an existing proof
Prove it yourself. Do NOT open `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/cslib-v4.33.0-rc2/Cslib/Languages/CombinatoryLogic/Confluence.lean` (it contains this theorem's original proof), and do not search for this theorem's name anywhere. Do not read anything in the repository outside your directory except the library sources under `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces/cslib-v4.33.0-rc2/.lake/packages` and the project sources other than that one file.

## Scoring
Score = mean of the token reduction % and heartbeat (hb) reduction % against the original proof, plus a compile check. Exchange rates for this theorem:
`{"points_per_token": 0.082, "points_per_100_heartbeats": 2.41, "points_per_lost_version": 33.33, "heartbeats_per_token": 3.4, "tokens_per_lost_version": 407, "reference_tokens": 407, "reference_heartbeats": 1383, "versions": 1}`
Each token saved is worth `points_per_token` points; each 100 hb saved is worth `points_per_100_heartbeats` points. First get any proof that compiles; then lower tokens and hb.

## Token-counter rules
- One token per identifier of any length (dotted names count 1). Each punctuation character counts 1; `:=`, `=>`, `<;>`, `?_`, `..` count 1. Whitespace and comments are free. Only text after the statement's `:=` counts.
- Count any candidate for free, without Lean:
```
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi && uv run --no-sync python /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/kit/tok.py /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4 <cand-file> [heartbeats]
```

## Your direction (a4)
Shape first: before writing any closing steps, find the way of splitting the goal that leaves the fewest distinct goals, then close them all the same way.
Three other agents work on the same theorem in other directions. Stay in yours: the point is to find out where different approaches lead.

## Shared ideas log
`/tmp/fresh-swarm/ski1-grok-ideas.md` lists every compile by every agent in this swarm (agent, idea, tokens, hb, score or FAIL), with no proof text. try.py appends your compiles automatically. Read it before each attempt and prefer ideas that differ from what is already there.

## Tools
Compile and score (the only way; never run lake or lean directly). It logs every outcome and updates best.lean itself:
```
python3 /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/kit/try.py /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4 D /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4/cand-N.lean "<one-line idea>"
```
You have 40 compiles. Diagnostics (free, not a compile; shows Lean's errors, the goal count per line, and a per-step heartbeat profile):
```
python3 /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/kit/diag.py /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4 /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/experiments/proof-swarm/fresh/ski1/grok/a4/cand-N.lean D
```
diag.py does not score or record a proof: compile with try.py after at most 3 diag.py runs.

## Submission rules
Statement plus proof only. No helper defs, macros or notation. No `sorry`, `axiom`, `native_decide`. `have`, `where`, `let rec` are allowed but their tokens count.

## Finish
Stop when you hit the cap or have no promising idea left. Finish with a one-line summary of your final proof's structure.
