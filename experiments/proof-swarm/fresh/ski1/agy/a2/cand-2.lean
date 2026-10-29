theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1
  induction h1 generalizing c with
  | refl a => intro c h2; exact ⟨c, h2, .refl c⟩
  | red_I a =>
    intro c h2
    cases h2 with
    | refl => exact ⟨a, .refl a, .red_I a⟩
    | red_I => exact ⟨a, .refl a, .refl a⟩
    | par hI ha =>
      have := I_irreducible _ hI
      subst this
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    intro c h2
    cases h2 with
    | refl => exact ⟨a, .refl a, .red_K a b⟩
    | red_K => exact ⟨a, .refl a, .refl a⟩
    | par hKa hb =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible a _ hKa
      exact ⟨a', ha', .red_K a' _⟩
  | red_S a b c =>
    intro d h2
    cases h2 with
    | refl => exact ⟨_, .refl _, .red_S a b c⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hSab hc =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible a b _ hSab
      exact ⟨_, .par (.par ha' hc) (.par hb' hc), .red_S a' b' _⟩
  | par ha hb iha ihb =>
    intro c h2
    cases h2 with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      have := I_irreducible _ ha
      subst this
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨a', .red_K a' _, hb⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S a' b' _, .par (.par ha' hb) (.par hb' hb)⟩
    | par ha2 hb2 =>
      obtain ⟨da, h1a, h2a⟩ := iha _ ha2
      obtain ⟨db, h1b, h2b⟩ := ihb _ hb2
      exact ⟨da ⬝ db, .par h1a h1b, .par h2a h2b⟩
