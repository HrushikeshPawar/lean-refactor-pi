theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  open ParallelReduction in induction hab generalizing c with
  | refl => use c, hac, .refl _
  | red_I x => cases hac with
    | refl => use x, .refl _, red_I _
    | red_I => use x, .refl _, .refl _
    | par hI hx => cases I_irreducible _ hI; exact ⟨_, hx, red_I _⟩
  | red_K x _ => cases hac with
    | refl => use x, .refl _, red_K ..
    | red_K => use x, .refl _, .refl _
    | par hK _ => obtain ⟨x', hx, rfl⟩ := Ka_irreducible x _ hK; use x', hx, red_K ..
  | red_S x y _ => cases hac with
    | refl => exact ⟨_, .refl _, red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hz =>
      obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible x y _ hS
      exact ⟨_, par (par hx hz) (par hy hz), red_S ..⟩
  | par hx hy ix iy => cases hac with
    | refl => exact ⟨_, .refl _, par hx hy⟩
    | red_I => cases I_irreducible _ hx; exact ⟨_, red_I _, hy⟩
    | red_K => obtain ⟨u, hu, rfl⟩ := Ka_irreducible c _ hx; use u, red_K .., hu
    | red_S _ _ _ =>
      obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ hx
      exact ⟨_, red_S .., par (par hu hy) (par hv hy)⟩
    | par h k =>
      obtain ⟨p, a1, a2⟩ := ix h
      obtain ⟨q, b1, b2⟩ := iy k
      use p ⬝ q, par a1 b1, par a2 b2
