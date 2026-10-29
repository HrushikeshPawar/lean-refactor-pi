theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro x y z h1
  induction h1 generalizing z with
  | refl => intro h2; exact ⟨_, h2, .refl _⟩
  | red_I _ =>
    intro h2
    cases h2 with
    | par hI ha =>
      cases I_irreducible _ hI
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K _ _ =>
    intro h2
    cases h2 with
    | par hKa hb =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hKa
      exact ⟨_, ha, .red_K _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S _ _ _ =>
    intro h2
    cases h2 with
    | par hSab hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hSab
      exact ⟨_, (ha.par hc).par (hb.par hc), .red_S _ _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    intro h2
    cases h2 with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases I_irreducible _ ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, .red_K _ _, ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S _ _ _, (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      obtain ⟨d1, h1, h2⟩ := iha ha'
      obtain ⟨d2, h3, h4⟩ := ihb hb'
      exact ⟨_, h1.par h3, h2.par h4⟩
