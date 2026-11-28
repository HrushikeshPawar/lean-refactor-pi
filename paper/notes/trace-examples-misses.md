# Missed-improvement example: Lambda.denote_suffix_irrel (relational route)

All paths relative to `runs/pi-budget/`. Run suffix `-Lambda.denote_suffix_irrel-gpt-6.1-sol-r1`.
Runs: `full-` (Nov 1, $2.53), `p13d-` ($1.00), `n4-` ($0.52), `t2-` ($1.51), `d2-` ($0.75, Nov 4, winner).
Packet is identical across runs (reference 904 tokens, 4025 HB; step table s6 app 962 HB, s8 eq 627 HB; packet.txt lines 143-155).

## Outcomes (cold-checked submission.json in each run)
| run | tokens | heartbeats | proxy score | spend |
|---|---|---|---|---|
| full | 481 | 2983 | 57.56 | $2.53 |
| n4 | 634 | 3151 | 50.53 | $0.52 |
| p13d | 532 | 3512 | 51.30 | $1.00 |
| t2 | 525 | 2586 | 59.22 | $1.51 |
| d2 (submitted, manifest gain +23.67) | 349 | 676 | 81.53 | $0.75 |

d2 ran the whole proof as a different family: prove a relational `Denotes` extension lemma once (prefix `Denotes` extended by a suffix `HList`), weaken typing with `typeCheck_of_lcAt_aux`, then close with
`(Denotes_denote (ext hd bv₂)).symm.trans (Denotes_denote (ext hd bv₂'))` (d2/submission.lean, last line). No induction on `e`, no per-case inversions, so the app/eq steps that held ~40% of heartbeats vanish.
The other four runs all used `induction e` (or induction on the typing derivation) and plateaued at 2.6k-3.5k HB.

## What the agents had in front of them
`Denotes_denote` and `denote_Denotes` were visible to every other run: 36 mentions in full Sol session, 11 in n4, 6 in t2; 570/241/325/110 in worker sessions (full/n4/p13d/t2).
Strongest instance: the source Sol itself read (full, `session/2026-11-01T19-51-39-143Z_*.jsonl` line 38) contains, in `denote_app`'s own proof:

> `have hd_fn := denote_Denotes tcInterp opInterp fvarVal vt bvarVal fn (.arrow aty τ) h_fn` ... `have hd_app := Denotes.app bvarVal (h := h_app) hd_fn hd_arg` / `exact (Denotes_denote hd_app).symm`

That is the library showing the exact 3-line pattern that replaces the expensive app case.

## Where it was missed (verbatim thinking)
1. **p13d worker e98eb49c** (`p13d-.../sessions/e98eb49c6a0d409ab7362801a167175a/*.jsonl`, line 35). It proposes the winning ingredients, then drops them:
   > "Use `Denotes` and prove the theorem via `Denotes_denote` + a generalized Denotes congruence. But the same context mismatch issue appears in Denotes (indices Δ₁++Δ₂ vs Δ₁++Δ₂')."
   and in the same message: "Claim A: ... h₂' : HasTypeA (Δ₁++Δ₂) e τ by ... `typeCheck_of_lcAt_aux` ... no expression induction". Line 48: "Orchestrator's best uses expression induction... Our island must be different. Let's commit to HEq generalized induction". Result: n125, 1086 tokens, score 31.4 (lines 82, 90). Missed step: take `Denotes` at the *prefix* context Δ₁ (from `h_lc`) and extend it, instead of relating the two full contexts.
2. **n4 worker 7cc1e4ff** (`n4-.../sessions/7cc1e4ff*/*.jsonl`, lines 14, 18): "a simpler route ... use Denotes relational semantics and prove that both denote values equal via Denotes_denote / denote_Denotes" then line 18: "Alternatively a different structure: use Denotes. Both denote values satisfying Denotes ... but that is more work." and moves on to a bvarVal-agreement generalization.
3. **n4 Sol** (`n4-.../session/*.jsonl` line 76, job_message I3): "Biggest HB now abs rewrite/funext. ... or use denote_Denotes/Denotes_denote for binder. Do not repeat app transport trials." Sol named the lemmas but scoped them to one binder step of an existing expression-induction proof, i.e. kept micro-editing app/abs.
4. **full Sol** (`full-.../session/*.jsonl` lines 203-206): task "Whole new family: induction on typing derivation with generalized context prefix equation; avoids none annotations/inversions", thinking "Developing a Denotes induction" (line 206), but the brief sent did not mention `Denotes_denote`/`denote_Denotes`; ledger has 0 rows containing either name. Subsequent work: trims at 2.9k-3.9k HB (e.g. worker 4971b5ca line 78 "keep n170 eq ... Need other gains").

## What the winner did (d2 Sol, `d2-.../session/*.jsonl`)
- line 51 thinking "Searching Denotes equivalence"; the name search returned "Denotes: no hit" (tool miss: private/module-hidden name, fixed by the Nov 4 index), so Sol read the file instead (lines 18-20 show `denote_eq_true` using the pattern).
- line 73: brief "I-relation-retry: read Denotes relation and denote equivalence. Explore transporting relation across suffixes rather than denotation expression induction." A whole-proof family, not an edit of the best node.
- lines 109-126: `ext` lemma over `Denotes` plus a local `weaken` via `typeCheck_of_lcAt_aux` (idea refs relation-extension, relation-compatibility). ideas.jsonl: i44 392 tok / 648 HB / 80.18 verified within ~13 min of start, then i59 349 / 676 / 81.53.

## Plain explanation
Every earlier actor had seen the relational lemmas and even the library's own use of them, but each judged the route blocked by "the contexts differ" and so kept refining the induction-on-`e` proof whose cost the packet table had already shown. The winner asked a different question (extend a prefix derivation by a suffix, so the contexts never need to match) and framed it as a whole-proof family, which the improvement needed.

## Caveats
- d2 had the Nov 4 index (private names visible); earlier runs ran against the stale index, so some of the miss is tool-side, but the agents did read the lemma bodies in files (full line 38, p13d line 32, n4 line 14), so the relational idea was available to them.
- Different runs also differ in model luck; this is a single-row case, five runs, same packet and same models (Sol gpt-6.1 + DS workers).
