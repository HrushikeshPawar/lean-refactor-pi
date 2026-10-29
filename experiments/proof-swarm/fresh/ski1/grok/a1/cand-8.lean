theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => exact ⟨c, hac, .refl _⟩
  | red_I x => cases hac with
    | refl => exact ⟨x, .refl _, .red_I _⟩
    | red_I => exact ⟨_, .refl _, .refl _⟩
    | par hI hx => cases I_irreducible _ hI; exact ⟨_, hx, .red_I _⟩
  | red_K x y => cases hac with
    | refl => exact ⟨x, .refl _, .red_K ..⟩
    | red_K => exact ⟨_, .refl _, .refl _⟩
    | par hK _ => obtain ⟨x', hx, rfl⟩ := Ka_irreducible x _ hK; exact ⟨x', hx, .red_K ..⟩
  | red_S x y z => cases hac with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hz => obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible x y _ hS
      exact ⟨_, .par (.par hx hz) (.par hy hz), .red_S ..⟩
  | par hx hy ix iy => cases hac with
    | refl => exact ⟨_, .refl _, .par hx hy⟩
    | red_I => cases I_irreducible _ hx; exact ⟨_, .red_I _, hy⟩
    | red_K => obtain ⟨u, hu, rfl⟩ := Ka_irreducible c _ hx; exact ⟨u, .red_K .., hu⟩
    | red_S u v w => obtain ⟨u', v', hu, hv, rfl⟩ := Sab_irreducible u v _ hx
      exact ⟨_, .red_S .., .par (.par hu hy) (.par hv hy)⟩
    | par h1 h2 => obtain ⟨p, a1, a2⟩ := ix h1; obtain ⟨q, b1, b2⟩ := iy h2
      exact ⟨p ⬝ q, .par a1 b1, .par a2 b2⟩
