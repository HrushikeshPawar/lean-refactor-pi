import json, os
K = os.path.dirname(os.path.abspath(__file__))   # kit dir: try.py, diag.py, meta.json
S = os.path.dirname(K)                           # experiment root; agents need absolute paths
R = f"{S}/rows"                                  # one directory per row
meta = json.load(open(f"{K}/meta.json"))
TPL = '''# Task: shorten a Lean 4 proof

Row: `{row}`
Your directory: `{R}/{k}` (work ONLY here; never edit files outside it).

## Goal
Shorten the proof's token count without raising heartbeats (hb) much, or cut heartbeats at no token cost. Files in your directory:
- `proof.lean`: the original proof (statement plus proof), the baseline of this swarm.
- `best.lean`: the current best passing proof, shared by the 2 lanes working on this row. The other lane updates it too.
- `ledger.md`: every attempt by both lanes, rejections included (lane | cand | idea | tokens | hb | proxy | result).
- `progress.jsonl`: machine-readable log of every event (compile, reject, diag, newbest) by both lanes.
- `best.json`: score of best.lean.
{prior_line}
## Scoring
Your row score is the mean of token-reduction % and hb-reduction % versus the reference. Exchange rates for this row:
`{rates}`
So each token saved is worth `points_per_token` points and each 100 hb saved `points_per_100_heartbeats` points. Lower is better on both; a candidate that saves tokens but costs many hb can lose points. The starting point is already strong, so gains are small: every accepted gain counts.

## Token-counter rules
- One token per identifier of any length (dotted names count 1).
- Each punctuation character counts 1; `:=`, `=>`, `<;>`, `?_`, `..` each count 1.
- Whitespace and comments are free.
- Only text after the theorem's first `:=` counts (the statement is free).
- So dropping a namespace prefix (`Nat.foo` to `foo`) saves nothing, and it can cost heartbeats because Lean has more names to resolve.
- Check any count for free, with the official counter and no Lean, before you compile:
```
cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi && uv run --no-sync python {K}/tok.py {R}/{k} <cand-file> [heartbeats]
```
It prints the candidate's tokens against the best, the estimated score at best.lean's heartbeats (or at the heartbeats you give), how many tokens 100 hb are worth here, and the tokens on each proof line.

## Submission rules
- Submit the statement plus proof only. No helper defs, macros, or notations. No `sorry`, `axiom`, `native_decide`.
- `have`, `where`, `let rec` are allowed but their tokens are counted.
- Keep the statement exactly as in proof.lean.

## Source context
The theorem lives in this Lean project file (read it and its neighbours for available lemmas, namespaces, and variables):
`{srcfile}`
Search the surrounding project directory (grep) for useful library lemmas. Lemmas defined earlier in that file are usable.
{mathlib_line}Search with your file-search tool rather than shell commands.

{lane_section}
## Diagnostics (use them; they show where the cost is)
Before you design anything, run this on best.lean, FIRST:
```
python3 {K}/diag.py {R}/{k} {R}/{k}/best.lean {L}
```
and run it again on any candidate after a structural change (about {secs} per call; it is not a score and does not count against the compile cap). It prints, in one call:
1. The 8 costliest tactic steps with line numbers (per-tactic heartbeat profile, exclusive of nested steps). The profile heartbeats are inflated about 29% by tracing: use them only to rank steps. The official heartbeat count comes ONLY from try.py.
2. The goal count after each proof line (^ marks lines where goals jump up, v where they drop). Lines where the goal count jumps are where a stronger single call or a better lemma may save goals.
3. All warnings and info messages for the proof lines: linter warnings (unused simp args, unnecessary simpa, unused tactic) and "Try this" suggestions.
To see a `simp?` or `exact?` suggestion, write it in a scratch candidate file and run diag.py on it (it prints the "Try this" line).
For the three costliest steps, diag.py also prints "where it goes": the step's heartbeats split by kind of work. Unification (Lean matching types and implicit arguments) usually falls when you give explicit arguments, `(e : T)` type ascriptions or `@lemma` with the instances named; reduction (unfolding definitions) falls when you state the unfolded form or rewrite with the definition lemma; instance search falls when you name the instance; simp falls with a smaller simp set or a direct lemma.
When one term-style step (a long `exact`, `refine` or `have ... :=` term) holds most of the cost, the profile cannot see inside it. Split that term into `have` steps in a scratch candidate, run diag.py on the scratch candidate to see which piece is expensive, then fix that piece and fold the term back.
Read progress.jsonl and ledger.md before each attempt.
Do not read the source of try.py or diag.py: how to use them is written here, and reading them costs turns.

## Where to attack, in this order
1. The costliest step in diag.py's profile. Read its "where it goes" line and pick the fix for that kind of work (see Diagnostics).
2. Before compiling, run tok.py on the candidate: if the estimated score cannot beat the best even with a fair heartbeat saving, change the idea, not the compile.
3. Make the fix inside the existing step when you can (explicit arguments, an ascription, a named instance) so the proof does not grow.
4. Only then look for token trims elsewhere, starting with the lines tok.py shows as longest.

## Common Lean elaboration traps seen on these rows
- An implicit measure, type or instance left for Lean to infer can get stuck (`typeclass instance problem is stuck`, a metavariable in the error): name it, for example `(μ := μ)` or an ascription on the term.
- `f * g` (product of functions) and `fun y => f y * g y` are equal by definition but do not match syntactically in `simpa`/`rw`: rewrite with `Pi.mul_apply` or state the goal with `show`.
- `$` and `|>` bind loosely: in `simpa using h |> foo` or `exact a $ b` check what the operator applies to, or use parentheses.

## Lessons from earlier attempts on these rows
- In the first attempt every agent spent its whole time reading sources and running diag.py on variants; not one candidate went through try.py, so nothing was scored or logged as tried. diag.py is not a compile: it does not check the proof, does not score it and does not update best.lean.
- So: run diag.py on best.lean once, then compile your first candidate with try.py within your next few actions.
- diag.py also prints Lean's errors for a candidate, and it is free: use it to check that a candidate elaborates before you spend a try.py compile on it. But do not stay in diag.py: after at most 3 diag.py runs, compile your best candidate with try.py.
- Explicit arguments, type ascriptions or a `let` cut unification in the step they are added to, but on one row the cost moved to the new steps and the total did not fall (the step's unification went 430 to 274, the proof's total stayed flat, and it cost 11 tokens). Check the total in diag.py before you compile such a change.
- Read this row's exchange rates first: where 100 hb is worth many tokens, cut heartbeats; where it is worth few, cut tokens. A change that grows the proof must save more heartbeats than its tokens are worth (tok.py prints the rate).
- Candidate files from earlier attempts may exist. Number your new files after the highest existing cand-<lane>-N.lean.

## Rules of work
- Before every attempt, read `progress.jsonl` and `ledger.md`{prior_rule}, and do not repeat an idea already listed (by anyone). Also re-read `best.lean`.
- Build on the current best.lean, which the other lane may update. Re-read it before each new candidate.
- Write each candidate to `{R}/{k}/cand-{L}-N.lean` (N = 1, 2, ...). Never edit best.lean yourself.
- Do not brute-force closer lists (no sweeps of `simp`/`grind`/`aesop` variants).

## Compiling (the only way; never run arena-check, lake or lean directly)
```
python3 {K}/try.py {R}/{k} {L} {R}/{k}/cand-{L}-N.lean "<one-line idea>"
```
Every outcome, rejections included, is logged. It prints the proof's warnings when the checker reports any. It rejects normalized duplicates of anything anyone tried (exit 3){rule15}, caps you at 25 compiles (exit 5), compiles, appends to ledger.md, and updates best.lean itself (prints NEW BEST). If it prints STUCK, follow its instruction: read ledger.md, then pick an untried idea from your lane or restart from the current best.lean. Compile one candidate at a time. Do not edit anything else in the repo.

## Finish
Stop when you hit the cap or have no promising idea left. Finish with a one-line summary.
'''
LANE_D = '''## Your lane: D (Trim)
Tactic-level token and heartbeat polish: the lane that produced every gain in earlier swarms. Run diag.py on best.lean first to see the costliest steps, then make small edits: shorter argument lists, dropping redundant `only` lists or type ascriptions, merging steps, replacing a costly tactic by a cheaper equivalent, applying linter warnings and `simp?` suggestions. Re-run diag.py after each gain, since the hot steps change. Re-start your trims whenever best.lean changes.
This is the TRIM lane: small edits are fine, and the 15% rule does not apply to you. The other lane (R) does redesigns; do not duplicate it.
One other agent works on this same row in lane R.
'''
LANE_R = '''## Your lane: R (Redesign)
Call diag.py on best.lean FIRST. Then go after the costliest steps and any line where the goal count jumps (^), using a different tactic or lemma, or restructuring that part of the proof. Think like a Lean expert redesigning the proof's shape: fewer goals, a better induction/ext/case principle, existing library lemmas (grep the workspace), a stronger single call, a term-mode replacement for a tactic block.
This is the REDESIGN lane: each candidate must change at least 15% of the proof tokens versus EITHER the current best.lean OR the original proof.lean (it passes if either measure reaches 15%, so you may also restart from the original proof.lean's shape), OR change at least 5% without being longer than best.lean (for example a rewrite of the costliest step); otherwise try.py rejects it (exit 4 TOO CLOSE). A redesign that grows the proof rarely wins: check it with tok.py first. Lane D does the small trims; do not do those.
One other agent works on this same row in lane D.
'''
SECS = {"fund": "15 s", "fsub": "30 s", "fiber": "1 min", "inter": "1 min", "ski": "30 s", "inits": "1 min", "ccs": "1 min", "extold": "1 min"}
for k, m in meta.items():
    has_prior = os.path.exists(f"{R}/{k}/prior.md")
    for L in "DR":
        txt = TPL.format(
            row=m["row"], K=K, R=R, k=k, L=L, rates=m["rates"], srcfile=m["file"], mathlib_line=(f"Mathlib's sources are in `{m['ws']}/.lake/packages/mathlib/Mathlib` (inside a hidden `.lake` folder, so a search from the project root skips them: search that path directly). " if os.path.isdir(f"{m['ws']}/.lake/packages/mathlib") else f"Dependencies are under `{m['ws']}/.lake/packages` (hidden from a search from the project root). "), secs=SECS[k],
            prior_line=("- `prior.md`: notes from an earlier push on this row (what was tried, what worked). Do not repeat what failed there.\n" if has_prior else ""),
            prior_rule=(", `prior.md`" if has_prior else ""),
            lane_section=LANE_D if L == "D" else LANE_R,
            rule15=("; in lane R it also rejects too-close redesigns (exit 4)" if L == "R" else ""),
        )
        open(f"{R}/{k}/PROMPT-{L}.md", "w").write(txt)
