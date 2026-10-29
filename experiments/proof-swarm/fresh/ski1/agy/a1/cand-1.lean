theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab
  induction hab generalizing c with
  | refl =>
    intro hac
    exact ⟨c, hac, .refl c⟩
  | red_I a =>
    intro hac
    cases hac with
    | refl => exact ⟨a, .refl a, .red_I a⟩
    | red_I => exact ⟨a, .refl a, .refl a⟩
    | par hi ha =>
      rw [I_irreducible _ hi]
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    intro hac
    cases hac with
    | refl => exact ⟨a, .refl a, .red_K a b⟩
    | red_K => exact ⟨a, .refl a, .refl a⟩
    | par hk hb =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible a _ hk
      exact ⟨a', ha', .red_K a' _⟩
  | red_S a b c' =>
    intro hac
    cases hac with
    | refl => exact ⟨_, .refl _, .red_S a b c'⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hs hc =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible a b _ hs
      exact ⟨_, .par (.par ha' hc) (.par hb' hc), .red_S a' b' _⟩
  | par ha hb iha ihb =>
    intro hac
    cases hac with
    | refl => exact ⟨_, .refl _, .par ha hb⟩
    | red_I =>
      rw [I_irreducible _ ha]
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨a', .red_K a' _, ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S a' b' _, .par (.par ha' hb) (.par hb' hb)⟩
    | par hc hd =>
      obtain ⟨d1, hd1a, hd1b⟩ := iha hc
      obtain ⟨d2, hd2a, hd2b⟩ := ihb hd
      exact ⟨d1 ⬝ d2, .par hd1a hd2a, .par hd1b hd2b⟩
