theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  all_goals
    try cases I_irreducible _ ‹_›
    try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
    try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
    unfold Join
    constructor
    constructor
    all_goals first | exact ‹_› | exact .red_I _ | exact .red_K _ _ | exact .red_S _ _ _
      | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .par ‹_› ‹_› | exact .refl _
