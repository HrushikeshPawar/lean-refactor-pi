23:06:21 | D | cand-0.lean | induction on first reduction, cases on second, irreducible lemmas | 423 | 396 | 55.81 | PASS
23:17:10 | D | cand-3.lean | holes and dotdot witnesses after one induction and cases | 361 | 390 | 61.03 | PASS
23:23:47 | D | cand-5.lean | use for joins, cases on I-reductions, ellipsis on K and S | 333 | None | None | FAIL: don't know how to synthesize placeholder context: a b x y b'✝ : SKI a✝ : y ⭢ₚ b'✝ w✝ : SKI hx : x ⭢ₚ w✝ hp : (K ⬝ x) ⭢ₚ K ⬝ w✝ ⊢ SKI
23:25:00 | D | cand-5.lean | use on named joins, exact when ellipsis needs a witness hole | 343 | None | None | FAIL: don't know how to synthesize placeholder context: a b x y z : SKI ⊢ SKI
23:25:18 | D | cand-5.lean | use where the witness is named, exact on holes | 351 | 382 | 62.05 | PASS
23:29:25 | D | cand-5.lean | drop unused S binders; use when par proof fixes the witness | 340 | None | None | FAIL: don't know how to synthesize placeholder context: a b a✝ b✝ c✝ b'✝ : SKI hz : c✝ ⭢ₚ b'✝ w✝¹ w✝ : SKI hx : a✝ ⭢ₚ w✝¹ hy : b✝ ⭢ₚ w✝ hp : (S ⬝ a✝ ⬝ b✝) ⭢ₚ S ⬝ w✝¹ ⬝ w✝ ⊢ SKI
23:29:50 | D | cand-5.lean | unnamed S case; use on par-side joins | 342 | None | None | FAIL: don't know how to synthesize placeholder context: a b a✝ a'✝ b✝ b'✝ : SKI hl : a✝ ⭢ₚ a'✝ hr : b✝ ⭢ₚ b'✝ ihl : ∀ {c : SKI}, a✝ ⭢ₚ c → Join ParallelReduction a'✝ c ihr : ∀ {c : SKI}, b✝ ⭢ₚ c → Join Para
23:30:02 | D | cand-5.lean | omit unused S-case binders | 348 | 382 | 62.29 | PASS
23:30:22 | D | cand-5.lean | drop unused case binders | 342 | 382 | 62.78 | PASS
