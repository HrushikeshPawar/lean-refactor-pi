theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> aesop (add safe constructors ParallelReduction) (add safe cases ParallelReduction)
