theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> rename_i * <;> repeat' cases_type* ParallelReduction
