theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h₁ h₂
  induction h₁ generalizing c with
  | refl => exact ⟨c, h₂, .refl _⟩
  | red_I a =>
    cases h₂ with
    | refl => exact ⟨a, .refl _, .red_I _⟩
    | red_I => exact ⟨a, .refl _, .refl _⟩
    | par hI ha => cases I_irreducible .. hI; exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    cases h₂ with
    | refl => exact ⟨a, .refl _, .red_K ..⟩
    | red_K => exact ⟨a, .refl _, .refl _⟩
    | par hK hb => obtain ⟨a', ha, rfl⟩ := Ka_irreducible .. hK; exact ⟨a', ha, .red_K ..⟩
  | red_S a b c =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible .. hS
      exact ⟨_, .par (.par ha hc) (.par hb hc), .red_S ..⟩
  | par ha hb iha ihb =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I => cases I_irreducible .. ha; exact ⟨_, .red_I _, hb⟩
    | red_K => obtain ⟨a', ha', rfl⟩ := Ka_irreducible .. ha; exact ⟨a', .red_K .., ha'⟩
    | red_S =>
      obtain ⟨a', b', hA, hB, rfl⟩ := Sab_irreducible .. ha
      exact ⟨_, .red_S .., .par (.par hA hb) (.par hB hb)⟩
    | par ha2 hb2 =>
      obtain ⟨da, h1, h2⟩ := iha ha2
      obtain ⟨db, k1, k2⟩ := ihb hb2
      exact ⟨da ⬝ db, .par h1 k1, .par h2 k2⟩
