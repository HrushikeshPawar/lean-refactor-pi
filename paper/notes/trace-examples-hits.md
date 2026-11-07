# Trace examples: tool call -> big score jump

All paths are relative to `/mnt/SharedDrive/ActiveProjects/lean-refactor-pi/runs/`. Line numbers are 1-based lines of the session jsonl. Ledger "row" = line number in that run's `ledger.jsonl`; ts = ledger epoch seconds. Scores are the `proxy` (reference = 33.33).

Caveat for all examples: Sol's visible "thinking" in the session files is only the provider's reasoning summary (a bold title, 2-10 words, sometimes a few lines). Fuller reasoning exists only where the model wrote plain text thinking (workers, example 3 note). Excerpts below are therefore short and verbatim.

---

## Example 1 (strongest): Sol finds the `Denotes` bridge; 57.86 -> 81.53 (submitted)

- Run: `pi-budget/d2-Lambda.denote_suffix_irrel-gpt-6.1-sol-r1` (theorem `Lambda.denote_suffix_irrel`). Submitted: `submission/full-p14/manifest.jsonl` -> proof_id 820d007e, proxy 81.53, `p13` (previous submission) 57.86, gain 23.67; note "the route (Denotes bridge) was found by Sol".
- Actor: Sol. File: `pi-budget/d2-Lambda.denote_suffix_irrel-gpt-6.1-sol-r1/session/2026-11-04T10-59-31-372Z_d2-Lambda.denote_suffix_irrel-gpt-6.1-sol-r1.jsonl`.
- Trigger sequence:
  1. Line 62 (11:03:17Z), thinking title "**Diagnosing current sources**"; calls `diagnose {"node":"n20","measure":"both"}` and `search {"queries":["Lambda.Denotes","Lambda.denote_"],"kind":"name"}` (plus `read` of n20). Result line 65 (search): `2 queries, 1 exact ### Lambda.Denotes | ... | Strata/DL/Lambda/Denote/LExprDenote.lean:323 | exact`, then `Lambda.Denotes.op / .abs ...` and `Lambda.Denotes_denote` as prefix hits. Line 64 (diagnose) showed the 496-token proof dominated by duplicated typing inversions (`have uniq ...` 20 tok; heartbeat rows `rw` 465/200/181 HB, reduction 89%).
  2. Line 109 (11:09:24Z), thinking titles "**Forming prefix typing lemma** / **Formulating context-extension lemma** / **Generalizing suffix contexts**" then "**Preparing app-case proof** / **Building Denotes extension lemma**". Calls: `read {"handle":"decl:Lambda.Denotes"}`, `read {"handle":"decl:Lambda.HasTypeA_append_right"}`, and `scratch {"code":"#check Lambda.denote_Denotes\n#check Lambda.Denotes_denote\n#check Lambda.HasTypeA_append_right\n#check Lambda.LExpr.typeCheck_to_HasTypeA","from":["n37"],"note":"Check prefix relation t..."}`.
  3. Result line 112: `OK: errors 0 | #check Lambda.denote_Denotes {T} ... (h : LExpr.HasTypeA Δ e τ) : Denotes tcInterp opInterp fvarVal vt bvarVal e τ h (denote ...)` and `Lambda.Denotes_denote ...` -> both bridge lemmas exist.
  4. Lines 114 / 120 (11:10:11Z / 11:10:43Z): new root draft n38 (induction on the `Denotes` relation generalizing the context, with a `HasTypeA_append_right` weakening) -> n40 compiles.
- Before/after (ledger, mode=full):
  - row 650, ts 1793790527.4, proof 42104670: 488 tokens, 2881 HB, 58.15 (prior best, expression-induction proofs).
  - row 700, ts 1793790646.7, proof 6455d92a: 343 tokens, 570 HB, **82.63** (first Denotes-bridge proof; fast row 692 at ts ...645.30; this is the compile of n40 right after line 120).
  - row 987, ts 1793791056.9, proof 820d007e (submitted): **349 tokens, 676 HB, 81.53**. Run start (reference): 904 tokens, 4025 HB, 33.33.
  - Versus the previous submission (p13): 481 -> 349 tokens, 2981 -> 676 HB, 57.86 -> 81.53.
- Plain explanation: Sol first used `search`/`diagnose` to learn that a `Denotes` relation (and the lemmas converting to/from `denote`) exists; six minutes later it checked those two conversion lemmas with `#check`, and switched the whole proof from induction on the expression to induction on the `Denotes` derivation. That one structural change removed the repeated typing-inversion boilerplate and the expensive `rw` steps (score +24, heartbeats -77%).
- Note: the same bridge was missed earlier in this run because an earlier search for `Denotes` at line 51-52 returned "no hit" (index before the module-private-name fix); the line-65 search succeeded on the full name `Lambda.Denotes`. The related run `pi-budget/full-Lambda.denote_replaceMetadata-gpt-6.1-sol-r1` shows the same bridge found by a worker through `read` after `search` said "no hit" (its Sol thinking, line 96-99: "Search maybe `Lambda.Denotes` not indexed due to module. Read around after 314."). That run jumped 48.1 -> 87.49 (263 tokens, 666 HB) but via read, so it is a useful "index fix" contrast rather than a search hit.

---

## Example 2: Sol `search` returns `sq_lt_sq₀`; heartbeats 290k -> 35k, 46.59 -> ~82 -> 84.86 (submitted)

- Run: `pi-budget/full-putnam_1991_b1-gpt-6.1-sol-r1`. Submitted proof in `submission/full-p14/manifest.jsonl` (name putnam_1991_b1; later resumed run improved it to ~95).
- Actor: Sol. File: `pi-budget/full-putnam_1991_b1-gpt-6.1-sol-r1/session/2026-11-01T16-16-18-188Z_full-putnam_1991_b1-gpt-6.1-sol-r1.jsonl`.
- Lines 26-31:
  - Line 26 (16:22:41Z) result: n2 compiles, score 46.59, tokens 2505, heartbeats 290043; draft n3 "does not compile ... linarith failed to find a contradiction".
  - Line 28 (16:22:52Z) thinking (verbatim, whole summary): "**Fixing nlinarith square bounds**". Call: `search {"queries":["sq_le_sq₀","sq_lt_sq₀","sq_abs"],"kind":"name"}`.
  - Line 29 result: `3 queries, 3 exact ... sq_lt_sq₀ | ∀ {M₀} ... 0 ≤ a → 0 ≤ b → (a ^ 2 < b ^ 2 ↔ a < b) | Mathlib/Algebra/Order/GroupWithZero/Unbundled/Basic.lean:697 | exact`.
  - Line 31 (16:23:05Z): `run`/`compile` of n3 with the failing `nlinarith` replaced by `apply (sq_lt_sq₀ hp ht0).mp` then `omega`, move note "Use square-order equivalence for positive roots".
  - Line 32 result: `n11 compiles ... tokens 1452 (+7 vs n3, -1053 vs best) · heartbeats 35043 (-2635, -255000 vs best) · score 81.98`.
- Before/after (ledger of the run):
  - row 101, ts 1793550059.2, proof 1effe692, full: 2505 tokens, 290043 HB, **46.59**.
  - row 168, ts 1793550220.8, proof deeb6c21 (= n11), fast: 1452 tokens, 35043 HB (local score reported 81.98).
  - row 209, ts 1793550315.6, proof 7afe14cd, full: 1195 tokens, 32099 HB, **84.86**. (Reference: 3313 tokens, 342800 HB, 33.33.)
- Plain explanation: the `nlinarith` calls were what made the proof both fail and cost ~290k heartbeats. A name search confirmed the exact monotonicity lemma for squares `sq_lt_sq₀` exists, and using it turned the failing/expensive nonlinear step into one `apply` plus `omega`, cutting heartbeats about 8x and adding ~35 points.

---

## Example 3: Sol asks `diagnose` + `prices` on n4; a hotspot `convert` rewrite gives 75.26 -> 91.33 and HB 31855 -> 7132 (submitted run)

- Run: `pi-budget/full-putnam_2001_b1-gpt-6.1-sol-r1`; submitted proof ac5b4230 (93.77, 276 tokens, 5024 HB) from this run (`submission/full-p14/manifest.jsonl`).
- Actor: Sol. File: `pi-budget/full-putnam_2001_b1-gpt-6.1-sol-r1/session/2026-11-01T17-36-48-706Z_full-putnam_2001_b1-gpt-6.1-sol-r1.jsonl`.
- Lines 22-28:
  - Line 22 (17:38:53Z): `diagnose {"node":"n4","measure":"both"}`, `patterns {"node":"n4","step":"s5"}`, `read {"node":"n4","view":"prices"}` (n4: 344 tokens, 31855 HB, score 75.26).
  - Line 23 result: token breakdown (`L11 34 tok: have hz ...`) and "The traced run failed (Lean timed out while profiling.)" -- so the heartbeat half of `diagnose` did not return. The cost attribution that mattered arrived in the arena-context message on line 26: `Untried in n4: s9 24867 HB, s2 1412 HB`, where s9 is `convert hs using 1` (prices table line 25, s9 `convert hs using 1`).
  - Line 27 (17:40:18Z) thinking title: "**Proving pointwise identity**". Call: `compile` with move note "Prove scalar identity before rewriting sum instead of convert", when "Convert traverses nested sums and incurs expensive unification": the `convert hs using 1; apply Finset.sum_congr ...` tail is replaced by `have hw (k l) : (if colors k l = 0 then nums k l else 0) - (if colors k l = 1 ...) = w k l * nums k l`, then `simp_rw [← Finset.sum_sub_distrib, hw]; exact hs`.
  - Line 28 result: `n8 ... tokens 376 (+32 vs n4) · heartbeats 7132 (-24723) · score 91.33`.
  - Line 30: Sol writes to worker: "n4 convert hs used 24867 HB; scalar identity then simp_rw in n8 reduces to 7132 HB".
- Before/after (ledger): row 91, ts 1793554728.0, proof 96908595: 344 tokens, 31855 HB, 75.26 -> row 165, ts 1793554823.2, proof 8b9d0b35: 376 tokens, 7132 HB, **91.33**. Reference: 3178 tokens, 50246 HB.
- Plain explanation: the per-step heartbeat attribution pointed at one `convert` over nested sums (24,867 of 31,855 heartbeats). Sol replaced it by proving a scalar identity first and rewriting with `simp_rw`, which cut heartbeats 78% in one compile (+16 points).
- Honesty note: the heartbeat half of the `diagnose` call itself timed out; the 24867 HB figure reached Sol through the search-map "untried" line produced by the same measurement pipeline. Use this one as "cost attribution tooling" rather than "diagnose output verbatim". A clean `diagnose` success followed by a big drop: `pi-budget/fullc-FirstOrder.Language.schemaTruthStage_imp-gpt-6.1-sol-r1` worker `sessions/ba721d30e4014264a1bde09608ee5613/...jsonl` line 38 `diagnose {"node":"n238","measure":"both"}` -> compile at line 50: heartbeats 4191 (-18823), score 85.74 (not checked further; not verified as a headline jump).

---

## Rejected candidates (checked, do not use)

- `full-putnam_2019_a1` (diagnose n8 / n25, 51.7 -> 91.66): both `diagnose` heartbeat calls returned `diagnose_failed (Lean timed out while profiling)`; the jump came from a `decide` over `ZMod 9` found without diagnose.
- `full-putnam_2007_a1` (diagnose n6): `diagnose` failed ("The tool command failed"); the 49 -> 83 jump predates it.
- Many automatic hits of "search within 4 minutes before a jump" (p18 HermitianMat.inv_convex, Cox matsumoto) are workers searching in parallel while the jump came from a different actor; not causal without reading each worker, so omitted.
