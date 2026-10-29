theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => exact ⟨_, hac, .refl _⟩
  | red_I =>
    cases hac with
    | par hi ha =>
      cases hi
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K =>
    cases hac with
    | par hk hb =>
      obtain ⟨_, ha', rfl⟩ := Ka_irreducible _ _ hk
      exact ⟨_, ha', .red_K ..⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S =>
    cases hac with
    | par hs hc =>
      obtain ⟨_, _, ha', hb', rfl⟩ := Sab_irreducible _ _ _ hs
      exact ⟨_, (ha'.par hc).par (hb'.par hc), .red_S ..⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    cases hac with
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
    | par hc hd =>
      obtain ⟨_, h1, h2⟩ := iha hc
      obtain ⟨_, h3, h4⟩ := ihb hd
      exact ⟨_, h1.par h3, h2.par h4⟩
