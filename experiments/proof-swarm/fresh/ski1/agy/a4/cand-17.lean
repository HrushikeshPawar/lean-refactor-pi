theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro x y z h1
  induction h1 generalizing z with
  | refl => intro h2; exact ⟨_, h2, .refl _⟩
  | red_I _ =>
    intro h2
    cases h2 with
    | par hI ha =>
      cases hI
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K _ _ =>
    intro h2
    cases h2 with
    | par hKa hb =>
      obtain ⟨_, ha, rfl⟩ := Ka_irreducible _ _ hKa
      exact ⟨_, ha, .red_K _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S _ _ _ =>
    intro h2
    cases h2 with
    | par hSab hc =>
      obtain ⟨_, _, ha, hb, rfl⟩ := Sab_irreducible _ _ _ hSab
      exact ⟨_, (ha.par hc).par (hb.par hc), .red_S _ _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    intro h2
    cases h2 with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨_, ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, .red_K _ _, ha'⟩
    | red_S =>
      obtain ⟨_, _, ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S _ _ _, (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      obtain ⟨_, h1, h2⟩ := iha ha'
      obtain ⟨_, h3, h4⟩ := ihb hb'
      exact ⟨_, h1.par h3, h2.par h4⟩
