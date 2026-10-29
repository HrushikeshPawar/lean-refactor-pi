theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case red_K => cases g <;> sorry
  all_goals sorry
