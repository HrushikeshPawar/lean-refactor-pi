theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  case par.par =>
    rename_i _ _ _ _ _ _ ix iy _ _ h k
    obtain ⟨p, a1, a2⟩ := ix h
    obtain ⟨q, b1, b2⟩ := iy k
    exact ⟨p ⬝ q, .par a1 b1, .par a2 b2⟩
  case red_I.par | par.red_I =>
    cases I_irreducible _ ‹_›
    first | exact ⟨_, ‹_›, .red_I _⟩ | exact ⟨_, .red_I _, ‹_›⟩
  case red_K.par | par.red_K =>
    obtain ⟨u, hu, rfl⟩ := Ka_irreducible _ _ ‹_›
    first | exact ⟨u, hu, .red_K ..⟩ | exact ⟨u, .red_K .., hu⟩
  case red_S.par | par.red_S =>
    obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ ‹_›
    (first | exact ⟨_, .red_S .., .par (.par hu ‹_›) (.par hv ‹_›)⟩ | exact ⟨_, .par (.par hu ‹_›) (.par hv ‹_›), .red_S ..⟩)
  all_goals exact ⟨_,
    by first
      | exact .red_I _
      | exact .red_K ..
      | exact .red_S ..
      | exact .par ‹_› ‹_›
      | exact .refl ..,
    by first
      | exact .red_I _
      | exact .red_K ..
      | exact .red_S ..
      | exact .par ‹_› ‹_›
      | exact .refl ..⟩
