20:43:00 | D | cand-D-0.lean | baseline from v10-submission-a | 68 | 290 | 88.46 | PASS
20:56:27 | D | cand-D-1.lean | replace apply_rfl with rfl | 68 | 299 | 88.39 | PASS
21:02:21 | D | cand-D-2.lean | replace apply_rfl with refl | 68 | None | None | FAIL: unsolved goals case bisim Name : Type u Constant : Type v defs : Constant → Process Name Constant → Prop p q r : Process Name Constant h : p ~[lts] q s₁ s2 : Process Name Constant μ : Act Name s₁' : P
21:03:33 | D | cand-D-3.lean | replace wildcard binder y with _ in imp | 68 | 291 | 88.46 | PASS
21:04:12 | D | cand-D-4.lean | explicit ChoiceBisim instead of wildcard relation in symm_simulation | 68 | 292 | 88.45 | PASS
21:06:09 | D | cand-D-5.lean | replace all_goals expose_names with cases <;> expose_names | 68 | 291 | 88.46 | PASS
21:06:31 | D | cand-D-6.lean | replace both all_goals expose_names with cases <;> expose_names | 68 | 292 | 88.45 | PASS
21:24:30 | R | cand-R-1.lean | cases_type LTS.Tr to eliminate redundant all_goals expose_names | - | - | - | REJECT TOO_CLOSE: TOO CLOSE: lane R (redesign) must change at least 15% of tokens versus EITHER best.lean OR the original proof.lean, or change at least 5% without growing past best.lean's length; you changed 4.8% vs best.lean and 4.8% vs proof.lean at 93 vs 94 tokens. Use lane D for small trims.
21:24:58 | R | cand-R-2.lean | cases_type LTS.Tr to eliminate redundant all_goals expose_names with anonymous binders in imp | 67 | 306 | 88.46 | PASS
21:30:52 | R | cand-R-3.lean | cases_type LTS.Tr to eliminate both all_goals expose_names | - | - | - | REJECT TOO_CLOSE: TOO CLOSE: lane R (redesign) must change at least 15% of tokens versus EITHER best.lean OR the original proof.lean, or change at least 5% without growing past best.lean's length; you changed 4.8% vs best.lean and 4.8% vs proof.lean at 93 vs 94 tokens. Use lane D for small trims.
21:31:32 | R | cand-R-4.lean | cases_type LTS.Tr with exists instead of use | 67 | 400 | 87.65 | PASS
21:31:52 | R | cand-R-5.lean | cases_type LTS.Tr with one anonymous binder in second imp | 67 | 306 | 88.46 | PASS
21:33:21 | R | cand-R-7.lean | cases_type LTS.Tr with explicit ChoiceBisim.bisim constructor | 67 | 306 | 88.46 | PASS
