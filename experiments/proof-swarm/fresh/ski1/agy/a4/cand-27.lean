theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro x y z h1 h2
  induction h1 generalizing z with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par h hc =>
      first
      | cases I_irreducible _ h; exact ⟨_, hc, .red_I ..⟩
      | obtain ⟨_, ha, rfl⟩ := Ka_irreducible _ _ h; exact ⟨_, ha, .red_K ..⟩
      | obtain ⟨_, _, ha, hb, rfl⟩ := Sab_irreducible _ _ _ h
        exact ⟨_, (ha.par hc).par (hb.par hc), .red_S ..⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    cases h2 with
    | refl => exact ⟨_, .refl _, ha.par hb⟩
    | red_I | red_K | red_S =>
      first
      | cases I_irreducible _ ha; exact ⟨_, .red_I .., hb⟩
      | obtain ⟨_, ha', rfl⟩ := Ka_irreducible _ _ ha; exact ⟨_, .red_K .., ha'⟩
      | obtain ⟨_, _, ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
        exact ⟨_, .red_S .., (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      obtain ⟨_, h1, h2⟩ := iha ha'
      obtain ⟨_, h3, h4⟩ := ihb hb'
      exact ⟨_, h1.par h3, h2.par h4⟩
