theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I a =>
    cases h2 with
    | par hI ha =>
      cases I_irreducible _ hI
      exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K a b =>
    cases h2 with
    | par hKa hb =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible a _ hKa
      exact ⟨_, ha, .red_K _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_S a b c =>
    cases h2 with
    | par hSab hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible a b _ hSab
      exact ⟨_, .par (.par ha hc) (.par hb hc), .red_S _ _ _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb =>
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
      exact ⟨_, .red_S _ _ _, .par (.par ha' hb) (.par hb' hb)⟩
    | par ha' hb' =>
      obtain ⟨x, hx1, hx2⟩ := iha ha'
      obtain ⟨y, hy1, hy2⟩ := ihb hb'
      exact ⟨_, .par hx1 hy1, .par hx2 hy2⟩
