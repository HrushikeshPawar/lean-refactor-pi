# Heartbeat-sink examples from DeepSeek worker traces

All paths relative to /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/runs/pi-budget/. Line numbers are 1-based jsonl line numbers (jsonl index + 1). Both workers are deepseek-v4.1-flash (full-text thinking). Timestamps UTC.

## Example A (recommended): `assumption` that unfolded a formula type 52k times, FirstOrder.Language.schemaTruthStage_imp

- Run: `fullc-FirstOrder.Language.schemaTruthStage_imp-gpt-6.1-sol-r1` (submitted: runs/submission/full-p14/manifest.jsonl, origin proof a0ed7550..., 257 tokens, 2142 HB, 88.15, cold check pass on both toolchains; p10 official was 84.61).
- Actor: DeepSeek worker session `130553fb` (actor job scope `merge`, "Combine n238, n126, n131, n237, n247 ... keep what raises the score"), file `sessions/130553fbca0f40b7855d5a70971d51b4/2026-11-03T06-46-34-301Z_130553fbca0f40b7855d5a70971d51b4.jsonl`, lines 10-38 (thinking at lines 10, 19, 29, 33, 37; tool results at 17, 30, 34, 38).
- Note: the first diagnose(heartbeats) on n238 failed ("too heavy for the kinds-of-work split", line 11) and the unfolds diagnose later worked; the sink numbers came from the per-line "Lines whose own tactic costs the most heartbeats" table in the arena context (line 17) and from diagnose(unfolds) (line 30). The jump comes from the change the worker made after reading those, not from elsewhere (one-line change, 1 step).

Sink as shown to the worker:
- Line 17 (arena context): `| 23 | \`· assumption\` | 16938 | 2 |` and `| 40 | \`tauto\` | 2939 | 1 |`, step s11 = 71 tokens, 18220 HB of 23014 total.
- Line 30 (diagnose unfolds): `L23 · assumption 16938 HB: elaborator unfolded: BoundedFormulaω 52479, BoundedFormulaω.imp 13121, Formulaω 10332, ...`

Thinking, line 19 (06:50:01): "Big cost: line 23 `· assumption` 16938 heartbeats, and line 40 tauto 2939. Step s11 71 tokens 18220 HB."
Thinking, line 29 (2026-11-04T01:32:38): "if [line 23] could be reduced to normal (say 500), total HB ~6500, which would vastly improve score ... +8.6 points! Massive."
Thinking, line 33-37 (01:33:05-01:33:51), after seeing goal vs hypothesis: "hp has `mapLanguage ... (φ.imp ψ')` while goal has `(mapLanguage ... φ).imp (mapLanguage ... ψ')` ... `assumption` must unfold BoundedFormulaω ... Fix: `simpa only [BoundedFormulaω.mapLanguage_imp] using hp` ... +6 tokens = 0.27 pts, but saves perhaps 16000 HB = 2.7 pts."
(A sibling worker had tried `exact hp` instead and got +17541 HB; the worker noted this and chose to rewrite the hypothesis into the goal's form instead.)

Replacement (tactic level, line 23): `assumption` -> `simpa only [BoundedFormulaω.mapLanguage_imp] using hp` (rewrites the completion hypothesis to the goal's syntactic form so no definitional unfolding is needed).

Before/after (ledger rows, runs/.../ledger.jsonl):
- Before: node n238, proof 542fef6e0ddb, 256 tokens, 23014 HB, score 84.61 (eval 2026-11-03T06:25:55Z).
- After: node n291, proof e3e0a67c7b4c, 262 tokens, 6109 HB, score 87.24 (eval 2026-11-04T01:33:59Z; worker tool result line 38 "n291 from n238: 1 lines changed, tokens 262 (+6), heartbeats 6109 (-16905)").
- Later merges in the same run (n305, 272 tok, 4132 HB, 87.14; final submitted proof a0ed7550, 257 tok, 2142 HB, 88.15 at 01:41:30Z) built on this fix.

Plain explanation: One innocent-looking `assumption` cost 74% of the proof's heartbeats because the goal and the hypothesis differed only by where `mapLanguage` sits, so Lean had to unfold the formula type tens of thousands of times to see they match. The worker read the per-line price and the unfold counts, rewrote the hypothesis into the goal's form with one lemma (6 extra tokens), and heartbeats fell 73% while the score rose 2.6 points.

## Example B: `split_ifs <;> simp_all <;> linarith` replaced by explicit order lemmas, putnam_1970_b5

- Run: `full-putnam_1970_b5-gpt-6.1-sol-r1` (submitted via full-p10..p15, final proof 136 tokens, 3213 HB, 97.51; reference 2134 tokens / 288949 HB).
- Actor: DeepSeek worker `57b75558`, job scope `island`, objective `heartbeats` ("heartbeat island"), file `sessions/57b7555896c44f73b474c604ba937209/2026-11-01T17-01-04-249Z_57b7555896c44f73b474c604ba937209.jsonl`, lines 55-61 (thinking 55 and 60, price table 57, orchestrator hint 59, compile result 61).

Sink as shown (line 57, `read prices` of n28):
`| s1 | 6-12 | 66 | 23295 | have hr (n : ℕ) : ramp n = fun x => max ... |` and "Nested measured span ... range 12:4-12:39: incl_hb 23083; tokens 5. `split_ifs <;> simp_all <;> linarith`. s1 holds 96% of this proof's heartbeats". Sol's relay (line 59): "I1: n28 reverse only 741 HB; s1 clamp proof 23295 HB dominates. Optimize that exact identity now."

Thinking (line 60, 17:16:27): "The huge 23k came from `simp_all` exploring many cases and linarith. ... Let's design explicit proof: ... explicit and should be cheap" (case on x <= -n, -n < x <= n, x > n, closing each with `max_eq_left`, `min_eq_left`, `min_eq_right`, `max_eq_right`).

Replacement (tactic level, only the clamp identity): `split_ifs <;> simp_all <;> linarith` -> `split_ifs with h1 h2` then three one-line `rw` closers using `max_eq_left (le_trans (min_le_left _ _) h1)`, `min_eq_left h2.2, max_eq_right h2.1.le`, `min_eq_right hnlt.le, max_eq_right (neg_le_self hn)`. (Compiled draft was the second of three drafts; the other two failed on `le_or_lt` not being found.)

Before/after (compile result line 61; ledger evals):
- Before: n28, 181 tokens, 24682 HB, score 94.33 (fast eval proof a46f9f3c7036, 2026-11-01T17:13:45Z).
- After: n35, proof ae3fda79753d, 231 tokens (+50), 2098 HB (-22584, -91.5%), score 96.15 (full eval 2026-11-01T17:18:44Z).
- Same worker then trimmed tokens to n42 (206 tok, 2049 HB, 96.55, eval 17:18:42Z), later runs reached 136 tok / 3213 HB / 97.51.

Plain explanation: The pointwise clamp identity was closed by a blanket `simp_all` plus `linarith` over many case splits, which cost 96% of the proof's heartbeats. The worker replaced it with three explicit case closers naming the right `min`/`max` lemmas, paying 50 tokens to cut heartbeats by 91%, and the score rose 1.8 points (smaller jump than A because this theorem was already near 94).

## Weaker or ruled-out candidates (for completeness)

- `full-ps_coprime_case_constant-gpt-6.1-sol-r1`, DS worker `e5a69809` (island): lines 31-35, n48 -> n54, 29839 -> 13052 HB, 41.60 -> 58.38 (+16.8) by replacing `have hsum ... nlinarith [h1,h2]; le_of_mul_le_mul_left; linarith` with one `nlinarith only [h1, h2, hrq, hpos]`. Thinking (line 34) names nlinarith/division as costly, but it argues from aggregate heartbeats of whole nodes (70098, 29839 vs 14904), no per-step price table was read before the change. Usable as a "tactic with default context vs `only`" illustration, but does not fit "saw the sink" as strictly.
- `full-Lambda.callOfLFunc_eraseMetadata_congr-gpt-6.1-sol-r1`, DS worker `347eb6e1`: price table shows `cases he <;> simp only at * <;> try trivial` = 1010 of 1880 HB (line 35); replaced by `cases he <;> try exact True.intro`, HB 1880 -> 1672, score 82.16 -> 83.06. Clean sink-naming and replacement, but the drop is small (reference 21250 HB already beaten by 91%).
- `full-HermitianMat.inv_convex` (192828 -> ~7300 HB, 90.7-94.3) and `full-Combine.master_lemma`, `full-putnam_1991_b1` (342800 -> 32947): the large drops there come from other workers' rewrites; the sessions inspected were merge jobs that only combined the existing nodes, or (putnam_1991 e2e1809b first phase) a diagnose that failed ("The tool command failed") while the big drop came from a different worker. Not used.
- `full-ps_coprime_case_constant` merge of ZetaZeros step1_double `bbbf7942` (n210 -> n227): the "jump" is a copy of another worker's best node; ruled out.
- `p18-Cslib.FLP.CanReachVia.subset_inp` `096c0359` (merge): diagnose showed `L30 grind 426 HB`, but HB was already 1644; ruled out as small.

## Caveat on Example A worker scope
Worker 130553fb is a `merge`-scope DS worker, not an `island` worker; its job text asked it to combine nodes but it chose to profile and attack the sink itself. If a pure heartbeat-island example is required, use Example B (57b75558).
