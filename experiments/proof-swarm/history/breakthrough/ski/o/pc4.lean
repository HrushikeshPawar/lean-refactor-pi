theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case par => rename_i i1 i2; clear i1 i2; cases g <;> sorry
  all_goals sorry
