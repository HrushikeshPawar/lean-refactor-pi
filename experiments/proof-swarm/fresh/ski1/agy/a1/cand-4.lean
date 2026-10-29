theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl => exact ⟨_, hac, .refl _⟩
  | red_I a =>
    cases hac with
    | refl => exact ⟨a, .refl a, .red_I a⟩
    | red_I => exact ⟨a, .refl a, .refl a⟩
    | par hi ha =>
      cases hi
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    cases hac with
    | refl => exact ⟨a, .refl a, .red_K a b⟩
    | red_K => exact ⟨a, .refl a, .refl a⟩
    | par hk hb =>
      have ⟨_, h, rfl⟩ := Ka_irreducible .. hk
      exact ⟨_, h, .red_K ..⟩
  | red_S a b c' =>
    cases hac with
    | refl => exact ⟨_, .refl _, .red_S a b c'⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hs hc =>
      have ⟨_, _, h1, h2, rfl⟩ := Sab_irreducible .. hs
      exact ⟨_, .par (.par h1 hc) (.par h2 hc), .red_S ..⟩
  | par ha hb iha ihb =>
    cases hac with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      cases ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      have ⟨_, h, rfl⟩ := Ka_irreducible .. ha
      exact ⟨_, .red_K .., h⟩
    | red_S =>
      have ⟨_, _, h1, h2, rfl⟩ := Sab_irreducible .. ha
      exact ⟨_, .red_S .., .par (.par h1 hb) (.par h2 hb)⟩
    | par hc hd =>
      have ⟨_, h1, h2⟩ := iha hc
      have ⟨_, h3, h4⟩ := ihb hd
      exact ⟨_, .par h1 h3, .par h2 h4⟩
