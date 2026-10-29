23:04:36 | D | cand-3.lean | induction on h1 with structured cases and term witnesses | 368 | None | None | FAIL: Application type mismatch: The argument ParallelReduction.red_I a has type (I ⬝ a) ⭢ₚ a but is expected to have type a ⭢ₚ a in the application And.intro (ParallelReduction.red_I a)
23:05:15 | D | cand-4.lean | induction on h1 with fixed refl orientations | 368 | 379 | 60.73 | PASS
23:07:02 | D | cand-6.lean | pure term-mode recursive pattern matching with subst | None | None | None | FAIL: {"ok": false, "name": "Cslib.SKI.parallelReduction_diamond", "mode": "fast", "error": "The statement must be followed directly by `:=`; got '\\n | _, _, _, .refl _, h2 => ⟨'."}
23:07:13 | D | cand-5.lean | wildcards in witnesses and induction h1 | 366 | 380 | 60.86 | PASS
23:08:27 | D | cand-8.lean | recursive term match via where with subst | 434 | 4116 | -34.75 | PASS
23:09:17 | D | cand-9.lean | intro h1 h2 with implicit a b c | 363 | None | None | FAIL: (lean.unknownIdentifier): Unknown identifier `c`
23:09:42 | D | cand-10.lean | collapse refl and head redexes using by constructor | 324 | 386 | 64.16 | PASS
23:10:10 | D | cand-11.lean | omit unused args in red_I, red_K, red_S branches | 318 | 386 | 64.65 | PASS
23:10:33 | D | cand-12.lean | cases on I reduction directly without lemma | 314 | 396 | 64.74 | PASS
23:11:42 | D | cand-14.lean | symmetric call to parallelReduction_diamond for redexes in par | 263 | None | None | FAIL: (lean.unknownIdentifier): Unknown identifier `h2`
23:12:00 | D | cand-15.lean | call parallelReduction_diamond with reconstructed by constructor | 266 | None | None | FAIL: fail to show termination for Cslib.SKI.parallelReduction_diamond with errors failed to infer structural recursion: Cannot use parameter h1: failed to eliminate recursive application parallelReduction_
23:14:06 | D | cand-17.lean | refl case using h1 directly | 313 | None | None | FAIL: (lean.unknownIdentifier): Unknown identifier `h1`
23:14:33 | D | cand-18.lean | use have with anonymous pattern unpacking on iha ihb | 314 | 443 | 63.61 | PASS
23:14:49 | D | cand-19.lean | pure term let expression in par case | 314 | 441 | 63.65 | PASS
23:15:40 | D | cand-20.lean | dot notation ha.par hb across proof | 307 | 398 | 65.26 | PASS
23:16:36 | D | cand-21.lean | intro h1 h2 with induction h1 directly | 302 | None | None | FAIL: Alternative `S` has not been provided
23:17:14 | D | cand-22.lean | replace red_K and red_S constructors with by constructor | 301 | 407 | 65.54 | PASS
23:17:53 | D | cand-23.lean | omit trailing binder in par hKa | 300 | 407 | 65.62 | PASS
23:18:40 | D | cand-24.lean | combine red_I red_K red_S with first in par case | 266 | None | None | FAIL: Invalid occurrence of the wildcard alternative `| _ => ...`: It must be the last alternative
23:18:58 | D | cand-25.lean | or-pattern red_I red_K red_S with par first and catchall last | 266 | 485 | 66.52 | PASS
23:19:28 | D | cand-26.lean | replace by constructor with explicit .red_X .. to reduce heartbeats | 266 | 475 | 66.76 | PASS
23:21:02 | D | cand-27.lean | replace obtain with rcases across all branches | 266 | 475 | 66.76 | PASS
23:23:34 | D | cand-29.lean | rcases with pair of induction hypotheses | 266 | 474 | 66.79 | PASS
23:24:29 | D | cand-30.lean | replace semicolons with newlines in first block | 263 | 474 | 67.04 | PASS
23:25:25 | D | cand-28.lean | test .refl .. in refl branch | 266 | 475 | 66.76 | PASS
