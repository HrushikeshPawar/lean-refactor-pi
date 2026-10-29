23:02:33 | D | cand-4.lean | induction hab cases hac try aesop | 19 | None | None | FAIL: unsolved goals case refl.refl a b a✝ : SKI ⊢ Join ParallelReduction a✝ a✝ case refl.red_I a b c : SKI ⊢ Join ParallelReduction (I ⬝ c) c case refl.red_K a b c b✝ : SKI ⊢ Join ParallelReduction (K ⬝ c 
23:04:41 | D | cand-5.lean | explicit induction and obtain irreducible | 382 | None | None | FAIL: Tactic `introN` failed: There are no additional binders or `let` bindings in the goal to introduce case refl a✝ b a c✝ : SKI c : a ⭢ₚ c✝ ⊢ Join ParallelReduction a c✝
23:05:07 | D | cand-6.lean | explicit induction and obtain irreducible with intro hac | 377 | None | None | FAIL: Application type mismatch: The argument ha has type a✝ ⭢ₚ a'✝ but is expected to have type a'✝ ⭢ₚ ?m.766 in the application ParallelReduction.par ha
23:05:28 | D | cand-7.lean | explicit induction with distinct variable z | 377 | None | None | FAIL: Application type mismatch: The argument ha has type a✝ ⭢ₚ a'✝ but is expected to have type a'✝ ⭢ₚ ?m.766 in the application ParallelReduction.par ha
23:06:24 | D | cand-8.lean | explicit induction full proof | 377 | 374 | 60.11 | PASS
23:08:54 | D | cand-11.lean | factor out refl and same-constructor with try constructor | 372 | None | None | FAIL: Tactic `introN` failed: There are no additional binders or `let` bindings in the goal to introduce case refl x y a✝¹ z : SKI a✝ : a✝¹ ⭢ₚ z ⊢ Join ParallelReduction a✝¹ z
23:09:14 | D | cand-12.lean | cases h2 with try constructor closing refl and head | 371 | None | None | FAIL: unsolved goals case a x y a b c a'✝ b'✝ : SKI a✝¹ : (S ⬝ a ⬝ b) ⭢ₚ a'✝ a✝ : c ⭢ₚ b'✝ ⊢ a'✝ ⭢ₚ a ⬝ c case a x y a b c a'✝ b'✝ : SKI a✝¹ : (S ⬝ a ⬝ b) ⭢ₚ a'✝ a✝ : c ⭢ₚ b'✝ ⊢ b'✝ ⭢ₚ b ⬝ c
23:09:39 | D | cand-13.lean | or-pattern refl and red_X with by constructor | 340 | 380 | 62.99 | PASS
23:10:13 | D | cand-14.lean | wildcards in red_X patterns and witnesses | 335 | None | None | FAIL: unsolved goals case red_I x y a✝ z : SKI ⊢ (I ⬝ a✝) ⭢ₚ z → Join ParallelReduction a✝ z
23:10:26 | D | cand-15.lean | wildcards in red_X and witnesses | 338 | 379 | 63.18 | PASS
23:11:05 | D | cand-16.lean | wildcard catchall in red_X cases and cases I_irreducible | 328 | 389 | 63.76 | PASS
23:12:12 | D | cand-17.lean | cases hI without lemma and anonymous witnesses | 324 | 399 | 63.85 | PASS
23:12:45 | D | cand-18.lean | omit arguments in red_I, red_K, red_S branches | 318 | 399 | 64.34 | PASS
23:15:15 | D | cand-21.lean | induction h1 generalizing z h2 eliminates all intro h2 | 308 | None | None | FAIL: Unnecessary `generalizing` argument: Variable `h2` is generalized automatically
23:15:36 | D | cand-22.lean | intro h2 upfront and auto generalized | 307 | 399 | 65.24 | PASS
23:16:33 | D | cand-23.lean | omit unused trailing binder in red_K | 306 | 399 | 65.32 | PASS
23:17:49 | D | cand-25.lean | use .. in red_K and red_S constructors | 300 | 398 | 65.84 | PASS
23:19:40 | D | cand-27.lean | or-pattern red_I red_K red_S with first tactic in both levels | 271 | 552 | 64.5 | PASS
23:20:37 | D | cand-28.lean | head or-pattern with first and explicit par branches with .. and cases ha | 265 | 475 | 66.85 | PASS
