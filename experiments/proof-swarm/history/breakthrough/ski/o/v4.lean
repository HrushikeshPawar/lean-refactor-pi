theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case red_S => match g with | _ => sorry
  all_goals sorry
