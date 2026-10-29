theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h₁ h₂
  induction h₁ generalizing c with
  | refl => exact ⟨c, h₂, .refl _⟩
  | red_I a =>
    cases h₂ with
    | refl => exact ⟨a, .refl _, .red_I _⟩
    | red_I => exact ⟨a, .refl _, .refl _⟩
    | par hI ha =>
      cases I_irreducible _ hI
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    cases h₂ with
    | refl => exact ⟨a, .refl _, .red_K _ _⟩
    | red_K => exact ⟨a, .refl _, .refl _⟩
    | par hK hb =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hK
      exact ⟨a', ha, .red_K _ _⟩
  | red_S a b c =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .red_S _ _ _⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hS
      exact ⟨_, .par (.par ha hc) (.par hb hc), .red_S _ _ _⟩
  | par ha hb iha ihb =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases I_irreducible _ ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨a', .red_K _ _, ha'⟩
    | red_S =>
      obtain ⟨a', b', hA, hB, rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S _ _ _, .par (.par hA hb) (.par hB hb)⟩
    | par ha2 hb2 =>
      obtain ⟨da, h1, h2⟩ := iha ha2
      obtain ⟨db, k1, k2⟩ := ihb hb2
      exact ⟨da ⬝ db, .par h1 k1, .par h2 k2⟩
