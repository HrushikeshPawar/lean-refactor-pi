theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I =>
    cases h2 with
    | par hI ha =>
      cases hI
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K =>
    cases h2 with
    | par hKa _ =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hKa
      exact ⟨_, ha, by constructor⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S =>
    cases h2 with
    | par hSab hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hSab
      exact ⟨_, (ha.par hc).par (hb.par hc), by constructor⟩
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
