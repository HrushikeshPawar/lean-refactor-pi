theorem parallelReduction_diamond : Diamond ParallelReduction := by
  exact ⟨_, ParallelReduction.refl _, ParallelReduction.red_I _⟩
  exact ⟨_, .refl _, .red_I _⟩
