theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .red_I _⟩
    | red_I => exact ⟨_, .refl _, .refl _⟩
    | par h ha => cases I_irreducible _ h; exact ⟨_, ha, .red_I _⟩
  | red_K =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .red_K ..⟩
    | red_K => exact ⟨_, .refl _, .refl _⟩
    | par h hb =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ h
      exact ⟨a', ha', .red_K ..⟩
  | red_S =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par h hc =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ h
      exact ⟨_, .par (.par ha' hc) (.par hb' hc), .red_S ..⟩
  | par ha hb iha ihb =>
    cases h2 with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases I_irreducible _ ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨a', .red_K .., ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S .., .par (.par ha' hb) (.par hb' hb)⟩
    | par ha2 hb2 =>
      obtain ⟨da, h1a, h2a⟩ := iha ha2
      obtain ⟨db, h1b, h2b⟩ := ihb hb2
      exact ⟨_, .par h1a h1b, .par h2a h2b⟩
