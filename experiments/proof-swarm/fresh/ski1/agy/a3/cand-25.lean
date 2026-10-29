theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par h a =>
      first
      | cases I_irreducible _ h; exact ⟨_, a, by constructor⟩
      | obtain ⟨_, ha, rfl⟩ := Ka_irreducible _ _ h; exact ⟨_, ha, by constructor⟩
      | obtain ⟨_, _, ha, hb, rfl⟩ := Sab_irreducible _ _ _ h; exact ⟨_, (ha.par a).par (hb.par a), by constructor⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    cases h2 with
    | refl => exact ⟨_, .refl _, ha.par hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, by constructor, ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, by constructor, (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      obtain ⟨x, hx1, hx2⟩ := iha ha'
      obtain ⟨y, hy1, hy2⟩ := ihb hb'
      exact ⟨_, hx1.par hy1, hx2.par hy2⟩
