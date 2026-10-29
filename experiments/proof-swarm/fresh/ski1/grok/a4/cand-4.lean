theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl _ => exact ⟨c, h2, .refl _⟩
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
  | red_I _ | red_K _ _ | red_S _ _ _ =>
    cases h2 <;> first
      | exact ⟨_, .refl _, .refl _⟩
      | exact ⟨_, .refl _, .red_I _⟩
      | (rename_i _ _ ha hb; cases I_irreducible _ ha; exact ⟨_, hb, .red_I _⟩)
      | (rename_i _ _ ha _; obtain ⟨_, hx, rfl⟩ := Ka_irreducible _ _ ha; exact ⟨_, hx, .red_K ..⟩)
      | (rename_i _ _ ha hb; obtain ⟨_, _, hx, hy, rfl⟩ := Sab_irreducible _ _ _ ha
         exact ⟨_, .par (.par hx hb) (.par hy hb), .red_S ..⟩)
      | exact ⟨_, .refl _, .red_K ..⟩
      | exact ⟨_, .refl _, .red_S ..⟩
