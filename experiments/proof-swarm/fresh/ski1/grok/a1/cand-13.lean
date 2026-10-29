theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => use c, hac, .refl _
  | red_I x => cases hac with
    | refl => use x, .refl _, .red_I _
    | red_I => use _, .refl _, .refl _
    | par hI hx => cases I_irreducible _ hI; use _, hx, .red_I _
  | red_K x y => cases hac with
    | refl => use x, .refl _, .red_K ..
    | red_K => use _, .refl _, .refl _
    | par hK _ => obtain ⟨x', hx, rfl⟩ := Ka_irreducible x _ hK; use x', hx, .red_K ..
  | red_S x y z => cases hac with
    | refl => use _, .refl _, .red_S ..
    | red_S => use _, .refl _, .refl _
    | par hS hz => obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible x y _ hS
      use _, .par (.par hx hz) (.par hy hz), .red_S ..
  | par hx hy ix iy => cases hac with
    | refl => use _, .refl _, .par hx hy
    | red_I => cases I_irreducible _ hx; use _, .red_I _, hy
    | red_K => obtain ⟨u, hu, rfl⟩ := Ka_irreducible c _ hx; use u, .red_K .., hu
    | red_S u v w => obtain ⟨u', v', hu, hv, rfl⟩ := Sab_irreducible u v _ hx
      use _, .red_S .., .par (.par hu hy) (.par hv hy)
    | par h k => obtain ⟨p, a1, a2⟩ := ix h; obtain ⟨q, b1, b2⟩ := iy k
      use p ⬝ q, .par a1 b1, .par a2 b2
