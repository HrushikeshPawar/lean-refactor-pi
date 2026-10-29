23:00:53 | a1 | explicit induction on hab and cases on hac | 381 tok | 383 hb | 59.57
23:02:02 | a2 | induction h1 generalizing c h2 with cases h2 | 375 tok | None hb | FAIL
23:02:28 | a2 | induction h1 with cases h2 on all branches | 375 tok | 372 hb | 60.32
23:02:33 | a4 | induction hab cases hac try aesop | 19 tok | None hb | FAIL
23:02:43 | a1 | cases on hi/ha and wildcard witnesses | 356 tok | 387 hb | 61.52
23:04:36 | a3 | induction on h1 with structured cases and term witnesses | 368 tok | None hb | FAIL
23:04:41 | a4 | explicit induction and obtain irreducible | 382 tok | None hb | FAIL
23:04:47 | a2 | streamline constructors and use cases I_irreducible | 352 tok | 379 hb | 62.04
23:05:07 | a4 | explicit induction and obtain irreducible with intro hac | 377 tok | None hb | FAIL
23:05:15 | a3 | induction on h1 with fixed refl orientations | 368 tok | 379 hb | 60.73
23:05:28 | a4 | explicit induction with distinct variable z | 377 tok | None hb | FAIL
23:05:45 | a2 | use .. in irreducible lemmas | 340 tok | None hb | FAIL
23:06:00 | a2 | Ka_irreducible .. and Sab_irreducible .. | 342 tok | None hb | FAIL
23:06:24 | a4 | explicit induction full proof | 377 tok | 374 hb | 60.11
23:06:45 | a2 | combine refl and head reduction cases with by constructor | 319 tok | 385 hb | 64.59
23:06:50 | a1 | anonymous patterns and wildcards | 353 tok | 389 hb | 61.71
23:07:02 | a3 | pure term-mode recursive pattern matching with subst | None tok | None hb | FAIL
23:07:13 | a3 | wildcards in witnesses and induction h1 | 366 tok | 380 hb | 60.86
23:07:27 | a2 | generalizing h2 and rcases iha, ihb | 319 tok | None hb | FAIL
23:07:58 | a2 | remove generalizing, use rcases on iha and ihb | 317 tok | None hb | FAIL
23:08:01 | a1 | combine refl and head reduction with by constructor | 320 tok | 395 hb | 64.27
23:08:15 | a2 | generalizing c with rcases on pairs iha ihb | 319 tok | 384 hb | 64.62
23:08:27 | a3 | recursive term match via where with subst | 434 tok | 4116 hb | -34.75
23:08:39 | a2 | rcases with anonymous witness for Ka_irreducible | 319 tok | None hb | FAIL
23:08:54 | a4 | factor out refl and same-constructor with try constructor | 372 tok | None hb | FAIL
23:09:05 | a1 | omit unused arguments in induction branches | 314 tok | 395 hb | 64.76
23:09:10 | a2 | wildcard for term witnesses in obtain and exact | 319 tok | 384 hb | 64.62
23:09:14 | a4 | cases h2 with try constructor closing refl and head | 371 tok | None hb | FAIL
23:09:17 | a3 | intro h1 h2 with implicit a b c | 363 tok | None hb | FAIL
23:09:32 | a2 | wildcard catchall in cases h2 | 313 tok | 385 hb | 65.09
23:09:39 | a4 | or-pattern refl and red_X with by constructor | 340 tok | 380 hb | 62.99
23:09:42 | a3 | collapse refl and head redexes using by constructor | 324 tok | 386 hb | 64.16
23:10:10 | a3 | omit unused args in red_I, red_K, red_S branches | 318 tok | 386 hb | 64.65
23:10:13 | a4 | wildcards in red_X patterns and witnesses | 335 tok | None hb | FAIL
23:10:26 | a4 | wildcards in red_X and witnesses | 338 tok | 379 hb | 63.18
23:10:33 | a3 | cases on I reduction directly without lemma | 314 tok | 396 hb | 64.74
23:10:42 | a2 | have with pair pattern match | 315 tok | None hb | FAIL
23:10:57 | a1 | wildcard catchall in cases hac | 308 tok | 395 hb | 65.25
23:11:05 | a4 | wildcard catchall in red_X cases and cases I_irreducible | 328 tok | 389 hb | 63.76
23:11:20 | a2 | cases on I reduction directly without lemma | 309 tok | 395 hb | 65.17
23:11:42 | a3 | symmetric call to parallelReduction_diamond for redexes in par | 263 tok | None hb | FAIL
23:11:56 | a2 | use h1 in par.refl case | 307 tok | None hb | FAIL
23:12:00 | a3 | call parallelReduction_diamond with reconstructed by constructor | 266 tok | None hb | FAIL
23:12:12 | a4 | cases hI without lemma and anonymous witnesses | 324 tok | 399 hb | 63.85
23:12:29 | a1 | anonymous binders in obtain patterns | 308 tok | 395 hb | 65.25
23:12:45 | a4 | omit arguments in red_I, red_K, red_S branches | 318 tok | 399 hb | 64.34
23:14:06 | a3 | refl case using h1 directly | 313 tok | None hb | FAIL
23:14:33 | a3 | use have with anonymous pattern unpacking on iha ihb | 314 tok | 443 hb | 63.61
23:14:49 | a3 | pure term let expression in par case | 314 tok | 441 hb | 63.65
23:15:00 | a1 | dot notation for ParallelReduction.par | 301 tok | 398 hb | 65.75
23:15:15 | a4 | induction h1 generalizing z h2 eliminates all intro h2 | 308 tok | None hb | FAIL
23:15:36 | a4 | intro h2 upfront and auto generalized | 307 tok | 399 hb | 65.24
23:15:40 | a3 | dot notation ha.par hb across proof | 307 tok | 398 hb | 65.26
23:15:52 | a2 | or-pattern red_I red_K red_S with first tactic | 271 tok | 526 hb | 65.13
23:16:18 | a2 | or-pattern red_I red_K red_S in both induction and cases | 276 tok | 670 hb | 61.25
23:16:33 | a4 | omit unused trailing binder in red_K | 306 tok | 399 hb | 65.32
23:16:36 | a3 | intro h1 h2 with induction h1 directly | 302 tok | None hb | FAIL
23:17:14 | a3 | replace red_K and red_S constructors with by constructor | 301 tok | 407 hb | 65.54
23:17:45 | a2 | dot notation for .par across proof and omit trailing binder in red_K | 301 tok | 397 hb | 65.78
23:17:49 | a4 | use .. in red_K and red_S constructors | 300 tok | 398 hb | 65.84
23:17:53 | a3 | omit trailing binder in par hKa | 300 tok | 407 hb | 65.62
23:18:04 | a2 | cases I_irreducible instead of cases h1 in first | 266 tok | 474 hb | 66.79
23:18:40 | a3 | combine red_I red_K red_S with first in par case | 266 tok | None hb | FAIL
23:18:45 | a2 | rcases instead of obtain in first block | 266 tok | 474 hb | 66.79
23:18:58 | a3 | or-pattern red_I red_K red_S with par first and catchall last | 266 tok | 485 hb | 66.52
23:19:28 | a3 | replace by constructor with explicit .red_X .. to reduce heartbeats | 266 tok | 475 hb | 66.76
23:19:38 | a2 | reverse order in first block | 266 tok | 492 hb | 66.36
23:19:40 | a4 | or-pattern red_I red_K red_S with first tactic in both levels | 271 tok | 552 hb | 64.5
23:20:09 | a2 | rcases in par branch for Ka and Sab | 266 tok | 474 hb | 66.79
23:20:37 | a4 | head or-pattern with first and explicit par branches with .. and cases ha | 265 tok | 475 hb | 66.85
23:21:02 | a3 | replace obtain with rcases across all branches | 266 tok | 475 hb | 66.76
23:23:34 | a3 | rcases with pair of induction hypotheses | 266 tok | 474 hb | 66.79
23:24:29 | a3 | replace semicolons with newlines in first block | 263 tok | 474 hb | 67.04
23:25:25 | a3 | test .refl .. in refl branch | 266 tok | 475 hb | 66.76
23:28:47 | a2 | replace semicolons with indentation in first block | 263 tok | 474 hb | 67.04
