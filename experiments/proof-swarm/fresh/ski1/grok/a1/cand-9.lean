theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  case par.par =>
    rename_i _ _ _ _ _ _ ix iy _ _ h k
    obtain ⟨p, a1, a2⟩ := ix h
    obtain ⟨q, b1, b2⟩ := iy k
    exact ⟨p ⬝ q, .par a1 b1, .par a2 b2⟩
  case red_I.par =>
    cases I_irreducible _ ‹_›
    exact ⟨_, ‹_›, .red_I _⟩
  case par.red_I =>
    cases I_irreducible _ ‹_›
    exact ⟨_, .red_I _, ‹_›⟩
  case red_K.par =>
    obtain ⟨x', hx, rfl⟩ := Ka_irreducible _ _ ‹_›
    exact ⟨x', hx, .red_K ..⟩
  case par.red_K =>
    obtain ⟨u, hu, rfl⟩ := Ka_irreducible _ _ ‹_›
    exact ⟨u, .red_K .., hu⟩
  case red_S.par =>
    obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible _ _ _ ‹_›
    exact ⟨_, .par (.par hx ‹_›) (.par hy ‹_›), .red_S ..⟩
  case par.red_S =>
    obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ ‹_›
    exact ⟨_, .red_S .., .par (.par hu ‹_›) (.par hv ‹_›)⟩
  all_goals
    unfold Join; apply Exists.intro; constructor
    all_goals (first
      | assumption
      | exact .red_I _
      | exact .red_K ..
      | exact .red_S ..
      | exact .par ‹_› ‹_›
      | exact .refl ..)
