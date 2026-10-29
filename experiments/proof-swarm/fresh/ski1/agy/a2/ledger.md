23:02:02 | D | cand-3.lean | induction h1 generalizing c h2 with cases h2 | 375 | None | None | FAIL: Application type mismatch: The argument hb has type b✝ ⭢ₚ b'✝ but is expected to have type c ⭢ₚ a' in the application ⟨ParallelReduction.red_K a' b'✝, hb⟩
23:02:28 | D | cand-4.lean | induction h1 with cases h2 on all branches | 375 | 372 | 60.32 | PASS
23:04:47 | D | cand-7.lean | streamline constructors and use cases I_irreducible | 352 | 379 | 62.04 | PASS
23:05:45 | D | cand-8.lean | use .. in irreducible lemmas | 340 | None | None | FAIL: Application type mismatch: The argument ParallelReduction.red_I ?m.228 has type (I ⬝ ?m.228) ⭢ₚ ?m.228 but is expected to have type (a'✝ ⬝ b'✝) ⭢ₚ b'✝ in the application ⟨ha, ParallelReduction.red_I ?
23:06:00 | D | cand-9.lean | Ka_irreducible .. and Sab_irreducible .. | 342 | None | None | FAIL: Tactic `subst` failed: invalid equality proof, it is not of the form (x = t) or (t = x) ?m.416 = K ⬝ a' case red_K.par a✝¹ b✝¹ a✝ b✝ a'✝ b'✝ : SKI h : (K ⬝ a✝) ⭢ₚ a'✝ hb : b✝ ⭢ₚ b'✝ a' : SKI ha' : ?m.
23:06:45 | D | cand-10.lean | combine refl and head reduction cases with by constructor | 319 | 385 | 64.59 | PASS
23:07:27 | D | cand-11.lean | generalizing h2 and rcases iha, ihb | 319 | None | None | FAIL: Unnecessary `generalizing` argument: Variable `h2` is generalized automatically
23:07:58 | D | cand-12.lean | remove generalizing, use rcases on iha and ihb | 317 | None | None | FAIL: Application type mismatch: The argument ha2 has type a✝ ⭢ₚ a'✝ but is expected to have type a✝ ⭢ₚ a'✝ ⬝ b'✝ in the application iha ha2
23:08:15 | D | cand-13.lean | generalizing c with rcases on pairs iha ihb | 319 | 384 | 64.62 | PASS
23:08:39 | D | cand-14.lean | rcases with anonymous witness for Ka_irreducible | 319 | None | None | FAIL: Application type mismatch: The argument h has type (K ⬝ a✝) ⭢ₚ K ⬝ w✝ but is expected to have type a✝ ⭢ₚ ?m.451 in the application And.intro h
23:09:10 | D | cand-15.lean | wildcard for term witnesses in obtain and exact | 319 | 384 | 64.62 | PASS
23:09:32 | D | cand-16.lean | wildcard catchall in cases h2 | 313 | 385 | 65.09 | PASS
23:10:42 | D | cand-18.lean | have with pair pattern match | 315 | None | None | FAIL: Invalid `⟨...⟩` notation: The expected type of this term could not be determined
23:11:20 | D | cand-19.lean | cases on I reduction directly without lemma | 309 | 395 | 65.17 | PASS
23:11:56 | D | cand-20.lean | use h1 in par.refl case | 307 | None | None | FAIL: (lean.unknownIdentifier): Unknown identifier `h1`
23:15:52 | D | cand-25.lean | or-pattern red_I red_K red_S with first tactic | 271 | 526 | 65.13 | PASS
23:16:18 | D | cand-26.lean | or-pattern red_I red_K red_S in both induction and cases | 276 | 670 | 61.25 | PASS
23:17:45 | D | cand-27.lean | dot notation for .par across proof and omit trailing binder in red_K | 301 | 397 | 65.78 | PASS
23:18:04 | D | cand-28.lean | cases I_irreducible instead of cases h1 in first | 266 | 474 | 66.79 | PASS
23:18:45 | D | cand-29.lean | rcases instead of obtain in first block | 266 | 474 | 66.79 | PASS
23:19:38 | D | cand-30.lean | reverse order in first block | 266 | 492 | 66.36 | PASS
23:20:09 | D | cand-31.lean | rcases in par branch for Ka and Sab | 266 | 474 | 66.79 | PASS
23:28:47 | D | cand-39.lean | replace semicolons with indentation in first block | 263 | 474 | 67.04 | PASS
