23:05:47 | D | cand-1.lean | explicit double induction on both parallel reductions | 415 | 391 | 56.59 | PASS
23:20:27 | D | cand-6.lean | one script: subst redexes then constructor race on both join sides | 175 | None | None | FAIL: too many variable names provided
23:22:26 | D | cand-6.lean | subst redex lemmas then race constructors; par.par via IH | 170 | 1192 | 57.35 | PASS
23:24:58 | D | cand-7.lean | cheap constructor pass then redex subst only on survivors | 213 | None | None | FAIL: unsolved goals case refl.refl a b a✝ : SKI ⊢ Join ParallelReduction a✝ a✝ case refl.red_I a b c : SKI ⊢ Join ParallelReduction (I ⬝ c) c case refl.red_K a b c b✝ : SKI ⊢ Join ParallelReduction (K ⬝ c 
23:25:23 | D | cand-7.lean | two-pass close: cheap constructors, then subst only leftovers | 227 | None | None | FAIL: unsolved goals case refl.refl.h.left a b a✝ : SKI ⊢ a✝ ⭢ₚ ?refl.refl.w case refl.refl.h.right a b a✝ : SKI ⊢ a✝ ⭢ₚ ?refl.refl.w case refl.refl.w a b a✝ : SKI ⊢ SKI case refl.red_I.h.left a b c : SKI ⊢
23:28:44 | D | cand-9.lean | explicit redex joins, cheap constructor race on the rest | 291 | None | None | FAIL: Type mismatch ParallelReduction.red_S ?m.1312 ?m.1313 ?m.1314 has type (S ⬝ ?m.1312 ⬝ ?m.1313 ⬝ ?m.1314) ⭢ₚ ?m.1312 ⬝ ?m.1314 ⬝ (?m.1313 ⬝ ?m.1314) but is expected to have type a✝ ⭢ₚ ?refl.refl.w
23:29:05 | D | cand-9.lean | explicit critical joins; refl race only on non-redex goals | - | - | - | REJECT DUPLICATE: DUPLICATE of D/cand-9.lean (explicit redex joins, cheap constructor race on the rest)
23:29:21 | D | cand-9.lean | critical cases explicit; refl ellipsis closes the disjoint ones | 291 | 633 | 60.91 | PASS
23:30:05 | D | cand-10.lean | merge mirror redex cases with first; race the rest | 256 | None | None | FAIL: unsolved goals case refl.refl a b a✝ : SKI ⊢ Join ParallelReduction a✝ a✝ case refl.red_I a b c : SKI ⊢ Join ParallelReduction (I ⬝ c) c case refl.red_K a b c b✝ : SKI ⊢ Join ParallelReduction (K ⬝ c 
23:30:47 | D | cand-10.lean | parenthesized first for mirrored S joins | 258 | None | None | FAIL: unsolved goals case refl.refl a b a✝ : SKI ⊢ Join ParallelReduction a✝ a✝ case refl.red_I a b c : SKI ⊢ Join ParallelReduction (I ⬝ c) c case refl.red_K a b c b✝ : SKI ⊢ Join ParallelReduction (K ⬝ c 
23:31:48 | D | cand-10.lean | one-line mirrored S first; cheap race after | - | - | - | REJECT DUPLICATE: DUPLICATE of D/cand-10.lean (parenthesized first for mirrored S joins)
23:32:01 | D | cand-10.lean | red_S branch before nested par in the mirror | 258 | 728 | 61.32 | PASS
23:34:47 | D | cand-11.lean | refine join mvars so refl is not racing a witness goal | 263 | None | None | FAIL: (lean.unknownIdentifier): Unknown constant `Cslib.SKI.refl` Note: Inferred this name from the expected resulting type of `.refl`: SKI
23:35:12 | D | cand-11.lean | exact join with two by-first sides, no witness goal | 280 | 731 | 59.45 | PASS
23:36:23 | D | cand-13.lean | use for joins, drop unused binders, ellipsis on K and S | 333 | None | None | FAIL: Alternative `par` has not been provided
23:36:41 | D | cand-13.lean | use tactic for every join witness | 337 | None | None | FAIL: Alternative `par` has not been provided
23:47:27 | D | cand-14.lean | open ParallelReduction; named use; dot only refl | 353 | 615 | 56.27 | PASS
23:50:00 | D | cand-15.lean | named induction, omit unused binders, rcases on redexes, dot constructors | 344 | 369 | 62.93 | PASS
23:50:51 | D | cand-15.lean | intro only proofs; rcases both induction hypotheses | 341 | None | None | FAIL: (lean.unknownIdentifier): Unknown identifier `c`
23:53:56 | D | cand-18.lean | cases on I proofs instead of I_irreducible; rcases both IHs | 340 | 379 | 63.02 | PASS
23:55:57 | D | cand-18.lean | apply Sab at hyp; drop unused S binders | 338 | 378 | 63.21 | PASS
23:56:50 | D | cand-19.lean | use for hole joins except the I-par witness | 326 | None | None | FAIL: don't know how to synthesize placeholder context: a b a✝ b✝ c✝ : SKI ⊢ SKI
23:57:11 | D | cand-19.lean | use where a side determines the witness | 330 | None | None | FAIL: don't know how to synthesize placeholder context: a b a✝ b✝ c✝ b'✝ : SKI hz : c✝ ⭢ₚ b'✝ x' y' : SKI hx : a✝ ⭢ₚ x' hy : b✝ ⭢ₚ y' ⊢ SKI
23:57:28 | D | cand-19.lean | use on par.refl and par.red_I only | 334 | None | None | FAIL: don't know how to synthesize placeholder context: a b a✝ a'✝ b✝ b'✝ : SKI hx : a✝ ⭢ₚ a'✝ hy : b✝ ⭢ₚ b'✝ ix : ∀ {c : SKI}, a✝ ⭢ₚ c → Join ParallelReduction a'✝ c iy : ∀ {c : SKI}, b✝ ⭢ₚ c → Join Parall
23:59:32 | D | cand-21.lean | one have destructs both induction hypotheses | 338 | None | None | FAIL: unsolved goals case par.par a b a✝ a'✝¹ b✝ b'✝¹ : SKI hx : a✝ ⭢ₚ a'✝¹ hy : b✝ ⭢ₚ b'✝¹ ix : ∀ {c : SKI}, a✝ ⭢ₚ c → Join ParallelReduction a'✝¹ c iy : ∀ {c : SKI}, b✝ ⭢ₚ c → Join ParallelReduction b'✝¹ 
00:01:16 | D | cand-22.lean | catchall non-par redex; first picks refl or the rule | 327 | 388 | 63.87 | PASS
00:02:02 | D | cand-23.lean | apply dot constructors inside the catch-all first | 321 | None | None | FAIL: unsolved goals a b x : SKI ⊢ (I ⬝ x) ⭢ₚ x
00:02:20 | D | cand-23.lean | apply refl in the catch-all, exact the redex rule | 324 | None | None | FAIL: unsolved goals a b x : SKI ⊢ (I ⬝ x) ⭢ₚ x
