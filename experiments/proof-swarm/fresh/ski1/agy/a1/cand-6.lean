theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => exact ⟨_, hac, .refl _⟩
  | red_I a =>
    cases hac with
    | refl => exact ⟨_, .refl _, .red_I _⟩
    | red_I => exact ⟨_, .refl _, .refl _⟩
    | par hi ha =>
      cases hi
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    cases hac with
    | refl => exact ⟨_, .refl _, .red_K ..⟩
    | red_K => exact ⟨_, .refl _, .refl _⟩
    | par hk hb =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ hk
      exact ⟨_, ha', .red_K ..⟩
  | red_S a b c' =>
    cases hac with
    | refl => exact ⟨_, .refl _, .red_S ..⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hs hc =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ hs
      exact ⟨_, .par (.par ha' hc) (.par hb' hc), .red_S ..⟩
  | par ha hb iha ihb =>
    cases hac with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨_, .red_K .., ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S .., .par (.par ha' hb) (.par hb' hb)⟩
    | par hc hd =>
      obtain ⟨_, h1, h2⟩ := iha hc
      obtain ⟨_, h3, h4⟩ := ihb hd
      exact ⟨_, .par h1 h3, .par h2 h4⟩
