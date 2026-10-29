20:42:40 | D | cand-D-0.lean | baseline from v10-submission-a | 64 | 175 | 89.1 | PASS
20:57:17 | D | cand-D-1.lean | apply updatedStatesInit this instead of assumption | 64 | 176 | 89.1 | PASS
21:18:47 | R | cand-R-1.lean | reorder cases and let to head of proof | 64 | 178 | 89.08 | PASS
21:19:50 | R | cand-R-2.lean | swap order of UpdateStatesUpdated and InitStatesUpdated cases | - | - | - | REJECT TOO_CLOSE: TOO CLOSE: lane R (redesign) must change at least 15% of tokens versus EITHER best.lean OR the original proof.lean, or change at least 5% without growing past best.lean's length; you changed 4.7% vs best.lean and 4.7% vs proof.lean at 64 vs 64 tokens. Use lane D for small trims.
21:20:10 | R | cand-R-3.lean | apply updatedStatesInit this and swap cases order | 64 | 176 | 89.1 | PASS
