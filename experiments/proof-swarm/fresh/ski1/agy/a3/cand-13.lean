theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ _ h1
  induction h1 with
  | refl => exact fun h2 => ⟨_, h2, .refl _⟩
  | red_I =>
    intro _ h2
    cases h2 with
    | par hI ha =>
      cases hI
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K =>
    intro _ h2
    cases h2 with
    | par hKa _ =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hKa
      exact ⟨_, ha, .red_K _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S =>
    intro _ h2
    cases h2 with
    | par hSab hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hSab
      exact ⟨_, .par (.par ha hc) (.par hb hc), .red_S _ _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
    intro _ h2
    cases h2 with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, .red_K _ _, ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S _ _ _, .par (.par ha' hb) (.par hb' hb)⟩
    | par ha' hb' =>
      obtain ⟨x, hx1, hx2⟩ := iha ha'
      obtain ⟨y, hy1, hy2⟩ := ihb hb'
      exact ⟨_, .par hx1 hy1, .par hx2 hy2⟩
