23:06:23 | D | cand-2.lean | induction then explicit cases on both reductions | 368 | 381 | 60.68 | PASS
23:06:26 | D | cand-3.lean | let rec match on both derivations, recurse on par | 365 | 2422 | 11.73 | PASS
23:14:38 | D | cand-8.lean | ellipsis args on the explicit case proof | 357 | None | None | FAIL: Tactic `cases` failed: major premise type is not an inductive type ?m.188 Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'usi
23:16:40 | D | cand-10.lean | use tactic plus constructor ellipsis | 335 | None | None | FAIL: don't know how to synthesize placeholder context: a✝ b✝ a b c : SKI ⊢ SKI
23:17:17 | D | cand-10.lean | use on named witnesses, exact on holes, constructor ellipsis | 347 | 369 | 62.69 | PASS
23:23:25 | D | cand-10.lean | match both induction hypotheses in one scrutinee | 349 | 411 | 61.51 | PASS
23:28:40 | D | cand-16.lean | omit unused case binders | 342 | 369 | 63.1 | PASS
