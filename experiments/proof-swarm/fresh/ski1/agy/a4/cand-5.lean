theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab
  induction hab generalizing c with
  | refl a => intro c hac; exact ⟨c, hac, .refl _⟩
  | red_I a =>
    intro c hac
    cases hac with
    | refl => exact ⟨a, .refl _, .red_I _⟩
    | red_I => exact ⟨a, .refl _, .refl _⟩
    | par hI ha =>
      obtain rfl := I_irreducible _ hI
      exact ⟨_, ha, .red_I _⟩
  | red_K a b =>
    intro c hac
    cases hac with
    | refl => exact ⟨a, .refl _, .red_K _ _⟩
    | red_K => exact ⟨a, .refl _, .refl _⟩
    | par hKa hb =>
      obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hKa
      exact ⟨a', ha, .red_K _ _⟩
  | red_S a b c =>
    intro d hac
    cases hac with
    | refl => exact ⟨_, .refl _, .red_S _ _ _⟩
    | red_S => exact ⟨_, .refl _, .refl _⟩
    | par hSab hc =>
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hSab
      exact ⟨_, (ha.par hc).par (hb.par hc), .red_S _ _ _⟩
  | par ha hb iha ihb =>
    intro c hac
    cases hac with
    | refl => exact ⟨_, .par ha hb, .refl _⟩
    | red_I =>
      obtain rfl := I_irreducible _ ha
      exact ⟨_, .red_I _, hb⟩
    | red_K =>
      obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha
      exact ⟨a', .red_K _ _, ha'⟩
    | red_S =>
      obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha
      exact ⟨_, .red_S _ _ _, (ha'.par hb).par (hb'.par hb)⟩
    | par ha' hb' =>
      obtain ⟨d1, hd1, hd1'⟩ := iha ha'
      obtain ⟨d2, hd2, hd2'⟩ := ihb hb'
      exact ⟨d1 ⬝ d2, hd1.par hd2, hd1'.par hd2'⟩
