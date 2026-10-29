theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · exact ⟨_, g, .refl _⟩
  all_goals cases g
