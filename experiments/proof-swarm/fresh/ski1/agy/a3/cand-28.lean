theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl ..⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par h a =>
      first
      | cases I_irreducible _ h; exact ⟨_, a, .red_I ..⟩
      | rcases Ka_irreducible _ _ h with ⟨_, ha, rfl⟩; exact ⟨_, ha, .red_K ..⟩
      | rcases Sab_irreducible _ _ _ h with ⟨_, _, ha, hb, rfl⟩; exact ⟨_, (ha.par a).par (hb.par a), .red_S ..⟩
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
      rcases iha ha' with ⟨_, hx1, hx2⟩
      rcases ihb hb' with ⟨_, hy1, hy2⟩
      exact ⟨_, hx1.par hy1, hx2.par hy2⟩
