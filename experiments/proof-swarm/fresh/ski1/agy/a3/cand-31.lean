theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par h a =>
      first
      | rcases I_irreducible _ h with rfl
        exact ⟨_, a, .red_I ..⟩
      | rcases Ka_irreducible _ _ h with ⟨_, ha, rfl⟩
        exact ⟨_, ha, .red_K ..⟩
      | rcases Sab_irreducible _ _ _ h with ⟨_, _, ha, hb, rfl⟩
        exact ⟨_, (ha.par a).par (hb.par a), .red_S ..⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    cases h2 with
    | refl => exact ⟨_, .refl _, ha.par hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I .., hb⟩
    | red_K =>
      rcases Ka_irreducible _ _ ha with ⟨_, ha', rfl⟩
      exact ⟨_, .red_K .., ha'⟩
    | red_S =>
      rcases Sab_irreducible _ _ _ ha with ⟨_, _, ha', hb', rfl⟩
      exact ⟨_, .red_S .., (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      rcases iha ha', ihb hb' with ⟨⟨_, h1, h2⟩, _, h3, h4⟩
      exact ⟨_, h1.par h3, h2.par h4⟩
