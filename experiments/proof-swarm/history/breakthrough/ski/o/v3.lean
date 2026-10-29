theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case red_S => induction g <;> sorry
  all_goals sorry
