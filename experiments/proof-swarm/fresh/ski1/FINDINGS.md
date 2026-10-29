# ski1: from-scratch swarm on `Cslib.SKI.parallelReduction_diamond` (2026-10-29)

8 agents, no harness: 4 agy (gemini-3.8-flash-medium) + 4 grok (grok-4.7, medium effort). Each got the statement with
`sorry`, the source file cut before the theorem (`context.lean`), one of 4 directions, the kit tools (try.py, diag.py,
tok.py), scoring rates and a per-CLI shared ideas log (one line per compile, no proof text). 40 compiles each.
Grok read limits were enforced (theorem file in every workspace, our rows/runs/history, other agents); agy's were
prompt-only. Setup: `setup.py`, `PROMPT.tpl`, `launch.sh`, `stop.sh` in `../`.

Reference points: original 407 tok / 1383 hb; harness best 80.86; Opus best (v10-submission-a) 130 / 342 / 81.11.

| Agent (direction) | Compiles | Best tok / hb / score | Structure |
|---|---|---|---|
| agy a1 (explicit first) | 8 | 301 / 398 / 65.75 | induction + cases, trivial cases merged |
| agy a2 (strong calls) | 23 | 263 / 474 / **67.04** | same |
| agy a3 (terms) | 25 | 263 / 474 / **67.04** | same |
| agy a4 (shape first) | 19 | 265 / 475 / 66.85 | same |
| grok a1 (explicit first) | 26 | 327 / 388 / 63.87 | went 415 -> **170 (uniform closer race, 1192 hb)** -> 258/728 -> back to the common shape |
| grok a2 (strong calls) | 7 | 342 / 369 / 63.10 | common shape, found independently of agy |
| grok a3 (terms) | 3 | 457 / 1024 / 37.89 | recursor + match term |
| grok a4 (shape first) | 9 | 342 / 382 / 62.78 | common shape variant |

Cost: grok $3.81 + 1.53 + 1.25 + 1.56 = **$8.15**; agy on subscription quota.
Files kept: `grok/a1/cand-6.lean` is the 170-token race proof; `ski1-{agy,grok}-ideas.md` are the shared logs.

## Findings
1. **The theorem has an attractor shape.** 6 of 8 ended on induction on one reduction + cases on the other with the
   trivial cases merged; grok a2 reached it with no access to agy's log. Directions alone do not create diversity here.
2. **A shared ideas log collapses a swarm into one island.** agy agents pairwise Lean-token similarity 0.82-0.89; they
   relayed one-line ideas ("by constructor", wildcards, dot notation, `;` -> newline) and plateaued together at ~263
   tokens. Grok agents read the log less and stayed at 0.34-0.59.
3. **Only one agent found the breakthrough route.** grok a1 reasoned its way to "infer the witnesses, race closers over
   all goals" (the idea behind the 130-token best) in ~25 min: 170 tokens, but 1192 hb because every failed `exact` in
   the race costs elaboration. The missing step is race -> targeted closers per case group.
4. **That route was lost to context compaction, not to its merits.** grok's history was compacted ("I am continuing the
   Lean proof task"); afterwards the agent targeted the common shape from the shared log ("target roughly 340 tokens
   and 370 hb") and finished at 327 / 388.
5. **CLI behaviour:** agy = fast incremental trims, copies ideas, quits early (8-25 of 40 compiles). grok = fewer slower
   turns, bigger structural moves, uses its budget, ~$1.5 per agent (a1 $3.8 over 144 turns).
6. **Terms direction is a trap here:** longer than the original and ~3x the hb.
7. **Bare ceiling ~67 vs harness ~81.** Every agent found a first proof in 3-10 min; the harness's value is the push
   from ~265 to ~130 tokens (a structural jump plus heartbeat-aware polishing).
8. **Measurement note:** `difflib.SequenceMatcher` with default autojunk gave garbage (asymmetric) similarities on long
   proofs; use Lean-token sequences with `autojunk=False`. Unrelated SKI proofs share ~0.3 of characters, ~0.05 of tokens.

## For the harness / next swarm
- Keep islands' ideas apart until late (or log only failures), or a winning idea homogenises everyone.
- Keep a structural jump alive even when its first score is worse (170 tok scored below the agent's start).
- After a uniform closer works, prompt the next move: split the race into per-case closers (diag.py ranks the race top).
- Bare agents need a durable notes file (route, why, next step) to survive context compaction; the harness's packets
  and idea board do this.
- Prompt gap: state that a candidate file is the full statement plus proof (grok agents spent turns trying to read try.py).
- The deny rule `**/Confluence.lean` also blocked `Cslib/Foundations/Relation/Confluence.lean` (defines `Diamond`).
