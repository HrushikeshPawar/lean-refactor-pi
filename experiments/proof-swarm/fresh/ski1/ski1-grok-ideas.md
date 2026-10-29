23:05:47 | a1 | explicit double induction on both parallel reductions | 415 tok | 391 hb | 56.59
23:06:21 | a4 | induction on first reduction, cases on second, irreducible lemmas | 423 tok | 396 hb | 55.81
23:06:23 | a2 | induction then explicit cases on both reductions | 368 tok | 381 hb | 60.68
23:06:26 | a2 | let rec match on both derivations, recurse on par | 365 tok | 2422 hb | 11.73
23:10:01 | a3 | term rec on one step, match the other, irreducible lemmas and subst | 493 tok | 1100 hb | 33.11
23:14:38 | a2 | ellipsis args on the explicit case proof | 357 tok | None hb | FAIL
23:16:40 | a2 | use tactic plus constructor ellipsis | 335 tok | None hb | FAIL
23:17:10 | a4 | holes and dotdot witnesses after one induction and cases | 361 tok | 390 hb | 61.03
23:17:17 | a2 | use on named witnesses, exact on holes, constructor ellipsis | 347 tok | 369 hb | 62.69
23:20:27 | a1 | one script: subst redexes then constructor race on both join sides | 175 tok | None hb | FAIL
23:22:04 | a3 | casesOn both steps with eq motive, noConfusion clashes, Join helper | 846 tok | 973 hb | 7.26
23:22:26 | a1 | subst redex lemmas then race constructors; par.par via IH | 170 tok | 1192 hb | 57.35
23:23:25 | a2 | match both induction hypotheses in one scrutinee | 349 tok | 411 hb | 61.51
23:23:47 | a4 | use for joins, cases on I-reductions, ellipsis on K and S | 333 tok | None hb | FAIL
23:24:31 | a3 | term rec plus match, Join helper, holes for par witnesses | 457 tok | 1024 hb | 37.89
23:24:58 | a1 | cheap constructor pass then redex subst only on survivors | 213 tok | None hb | FAIL
23:25:00 | a4 | use on named joins, exact when ellipsis needs a witness hole | 343 tok | None hb | FAIL
23:25:18 | a4 | use where the witness is named, exact on holes | 351 tok | 382 hb | 62.05
23:25:23 | a1 | two-pass close: cheap constructors, then subst only leftovers | 227 tok | None hb | FAIL
23:28:40 | a2 | omit unused case binders | 342 tok | 369 hb | 63.1
23:28:44 | a1 | explicit redex joins, cheap constructor race on the rest | 291 tok | None hb | FAIL
23:29:21 | a1 | critical cases explicit; refl ellipsis closes the disjoint ones | 291 tok | 633 hb | 60.91
23:29:25 | a4 | drop unused S binders; use when par proof fixes the witness | 340 tok | None hb | FAIL
23:29:50 | a4 | unnamed S case; use on par-side joins | 342 tok | None hb | FAIL
23:30:02 | a4 | omit unused S-case binders | 348 tok | 382 hb | 62.29
23:30:05 | a1 | merge mirror redex cases with first; race the rest | 256 tok | None hb | FAIL
23:30:22 | a4 | drop unused case binders | 342 tok | 382 hb | 62.78
23:30:47 | a1 | parenthesized first for mirrored S joins | 258 tok | None hb | FAIL
23:32:01 | a1 | red_S branch before nested par in the mirror | 258 tok | 728 hb | 61.32
23:34:47 | a1 | refine join mvars so refl is not racing a witness goal | 263 tok | None hb | FAIL
23:35:12 | a1 | exact join with two by-first sides, no witness goal | 280 tok | 731 hb | 59.45
23:36:23 | a1 | use for joins, drop unused binders, ellipsis on K and S | 333 tok | None hb | FAIL
23:36:41 | a1 | use tactic for every join witness | 337 tok | None hb | FAIL
23:47:27 | a1 | open ParallelReduction; named use; dot only refl | 353 tok | 615 hb | 56.27
23:50:00 | a1 | named induction, omit unused binders, rcases on redexes, dot constructors | 344 tok | 369 hb | 62.93
23:50:51 | a1 | intro only proofs; rcases both induction hypotheses | 341 tok | None hb | FAIL
23:53:56 | a1 | cases on I proofs instead of I_irreducible; rcases both IHs | 340 tok | 379 hb | 63.02
23:55:57 | a1 | apply Sab at hyp; drop unused S binders | 338 tok | 378 hb | 63.21
23:56:50 | a1 | use for hole joins except the I-par witness | 326 tok | None hb | FAIL
23:57:11 | a1 | use where a side determines the witness | 330 tok | None hb | FAIL
23:57:28 | a1 | use on par.refl and par.red_I only | 334 tok | None hb | FAIL
23:59:32 | a1 | one have destructs both induction hypotheses | 338 tok | None hb | FAIL
00:01:16 | a1 | catchall non-par redex; first picks refl or the rule | 327 tok | 388 hb | 63.87
00:02:02 | a1 | apply dot constructors inside the catch-all first | 321 tok | None hb | FAIL
00:02:20 | a1 | apply refl in the catch-all, exact the redex rule | 324 tok | None hb | FAIL
