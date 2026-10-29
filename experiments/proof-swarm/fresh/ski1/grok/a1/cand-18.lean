theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => use c, hac, .refl _
  | red_I x => cases hac with
    | refl => use x, .refl _, .red_I _
    | red_I => use x, .refl _, .refl _
    | par hI hx => cases hI; exact ⟨_, hx, .red_I _⟩
  | red_K x => cases hac with
    | refl => use x, .refl _, .red_K ..
    | red_K => use x, .refl _, .refl _
    | par hK => rcases Ka_irreducible x _ hK with ⟨x', hx, rfl⟩; use x', hx, .red_K ..
  | red_S => cases hac with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hz =>
      apply Sab_irreducible at hS
      rcases hS with ⟨x', y', hx, hy, rfl⟩
      exact ⟨_, .par (.par hx hz) (.par hy hz), .red_S ..⟩
  | par hx hy ix iy => cases hac with
    | refl => exact ⟨_, .refl _, .par hx hy⟩
    | red_I => cases hx; exact ⟨_, .red_I _, hy⟩
    | red_K => rcases Ka_irreducible c _ hx with ⟨u, hu, rfl⟩; use u, .red_K .., hu
    | red_S =>
      apply Sab_irreducible at hx
      rcases hx with ⟨u, v, hu, hv, rfl⟩
      exact ⟨_, .red_S .., .par (.par hu hy) (.par hv hy)⟩
    | par h k =>
      rcases ix h with ⟨p, a1, a2⟩
      rcases iy k with ⟨q, b1, b2⟩
      use p ⬝ q, .par a1 b1, .par a2 b2
