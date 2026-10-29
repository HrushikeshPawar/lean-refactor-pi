theorem parallelReduction_diamond : Diamond ParallelReduction := by
  have P {a a' b b' c c'} (ha : a ⭢ₚ a') (hb : b ⭢ₚ b') (hc : c ⭢ₚ c') :
      (a ⬝ c ⬝ (b ⬝ c)) ⭢ₚ a' ⬝ c' ⬝ (b' ⬝ c') := .par (.par ha hc) (.par hb hc)
  intro a b c h₁ h₂
  induction h₁ generalizing c with
  | refl => use c, h₂, .refl _
  | red_I a =>
    cases h₂ with
    | refl => use a, .refl _, .red_I _
    | red_I => use a, .refl _, .refl _
    | par hI ha => cases I_irreducible _ hI; exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    cases h₂ with
    | refl => use a, .refl _, .red_K ..
    | red_K => use a, .refl _, .refl _
    | par hK _ => obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hK; use a', ha, .red_K ..
  | red_S _ _ _ =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hS hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hS
      exact ⟨_, P ha hb hc, .red_S ..⟩
  | par ha hb iha ihb =>
    cases h₂ with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I => cases I_irreducible _ ha; exact ⟨_, .red_I _, hb⟩
    | red_K => obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha; use a', .red_K .., ha'
    | red_S =>
      obtain ⟨a', b', hA, hB, rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S .., P hA hB hb⟩
    | par ha2 hb2 =>
      obtain ⟨da, h1, h2⟩ := iha ha2
      obtain ⟨db, k1, k2⟩ := ihb hb2
      use da ⬝ db, .par h1 k1, .par h2 k2
