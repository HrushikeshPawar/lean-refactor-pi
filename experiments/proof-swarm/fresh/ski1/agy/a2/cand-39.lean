theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par h1 h2 =>
      first
      | cases I_irreducible _ h1
        exact ⟨_, h2, .red_I _⟩
      | obtain ⟨_, ha', rfl⟩ := Ka_irreducible _ _ h1
        exact ⟨_, ha', .red_K ..⟩
      | obtain ⟨_, _, ha', hb', rfl⟩ := Sab_irreducible _ _ _ h1
        exact ⟨_, (ha'.par h2).par (hb'.par h2), .red_S ..⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    cases h2 with
    | refl => exact ⟨_, .refl _, ha.par hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨_, ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, .red_K .., ha'⟩
    | red_S =>
      obtain ⟨_, _, ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S .., (ha'.par hb).par (hb'.par hb)⟩
    | par ha2 hb2 =>
      rcases iha ha2, ihb hb2 with ⟨⟨_, h1, h2⟩, _, h3, h4⟩
      exact ⟨_, h1.par h3, h2.par h4⟩
