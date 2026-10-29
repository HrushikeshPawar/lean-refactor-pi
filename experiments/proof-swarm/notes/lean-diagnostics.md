# Lean diagnostics experiments (EM = physlib-v4.32.0, SKI = cslib-v4.33.0-rc2)
Files/scripts: breakthrough/diag/ (run.sh, lsp.py, em_*.out). EM baseline compile 5-6 s, 5337 hb; SKI 2.7-7 s.
- Server returns severity 3 (info) for simp?/exact?/apply?/rw?/show_term "Try this"; linters are severity 2. engine.py drops info (lines 360/365/846 keep errors only). lean_session.render already prints info.
- Default-on linters that fire (warning, with Hint text): unusedSimpArgs (with strike-through fix), unnecessarySimpa, unusedTactic ("skip does nothing"). Clean golfed proofs: nothing fires.
- Not default (and silent on both best proofs): tacticAnalysis.rwMerge/mergeWithGrind/terminalToGrind/omegaToLia, flexible, style.multiGoal, extra.unreachableTactic, unnecessarySeqFocus. tryAtEachStepSimpAll: noise ("decide -> simp_all"), +14 s.
- linter.all true on EM: did not finish in 10 min (killed). Useless.
- trace.profiler true + trace.profiler.useHeartbeats true + threshold: per-tactic heartbeats (raw = hb*1000 ; sum ~6.3M raw with overhead). EM hot steps: simp only..at gauss 1329, rw[Time.deriv_eq..] 1633, simp only sub_apply 1114, simp only time_deriv_comm 862, ring 241, rw hc 190. #count_heartbeats under this trace = 6872 vs 5337 (+29% inflation) -> diagnostic only.
- profiler true (plain): no hb change (5339); per-category times only, no per-tactic at threshold 50.
- trace.profiler (time): per-tactic ms, e.g. rw 138 ms, simp 121 ms.
- diagnostics true: +2% hb (5448); global counts (unfolds, instances, kernel); simp lemma names for hyps appear as _uniq ids; no per-step attribution.
- simp? gave simp only [one_div, mul_inv_rev, ...] (cost ~ same). show_term ring: huge term, useless. trace.Meta.Tactic.simp.rewrite: lists each lemma fired with before/after, cheap (4 s). exact? 16-21 s and failed (needs side goals); apply? 18 s gave 3 partial refine suggestions; rw? 12 s.
- LSP plainGoal per tactic line (SKI diamond proof, 34 lines): 0.48 s total, goals count per step e.g. 1,5,0,14,4,...,21; server check 2.7 s. arena/lean_session.py goal() (plainGoal+plainTermGoal at one position) and try_snippets goals_after exist; one position per call.
