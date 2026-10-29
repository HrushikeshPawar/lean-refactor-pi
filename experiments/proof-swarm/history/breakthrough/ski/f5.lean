theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  cases h <;> cases g
