theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl _ => exact ⟨c, h2, .refl _⟩
  | red_I x =>
    cases h2 with
    | refl => exact ⟨x, .refl _, .red_I _⟩
    | red_I => exact ⟨x, .refl _, .refl _⟩
    | par h hx => cases h; exact ⟨_, hx, .red_I _⟩
  | red_K x y =>
    cases h2 with
    | refl => exact ⟨x, .refl _, .red_K ..⟩
    | red_K => exact ⟨x, .refl _, .refl _⟩
    | par hp _ => obtain ⟨_, hx, rfl⟩ := Ka_irreducible _ _ hp; exact ⟨_, hx, .red_K ..⟩
  | red_S x y z =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hp hz =>
      obtain ⟨_, _, hx, hy, rfl⟩ := Sab_irreducible _ _ _ hp
      exact ⟨_, .par (.par hx hz) (.par hy hz), .red_S ..⟩
  | par hl hr ihl ihr =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .par hl hr⟩
    | red_I => cases hl; exact ⟨_, .red_I _, hr⟩
    | red_K => obtain ⟨_, hx, rfl⟩ := Ka_irreducible _ _ hl; exact ⟨_, .red_K .., hx⟩
    | red_S _ _ _ =>
      obtain ⟨_, _, hx, hy, rfl⟩ := Sab_irreducible _ _ _ hl
      exact ⟨_, .red_S .., .par (.par hx hr) (.par hy hr)⟩
    | par hc1 hc2 =>
      obtain ⟨_, p, q⟩ := ihl hc1
      obtain ⟨_, p', q'⟩ := ihr hc2
      exact ⟨_, .par p p', .par q q'⟩
