theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case red_S => rcases g with _|_|_|_|_ <;> sorry
  all_goals sorry
