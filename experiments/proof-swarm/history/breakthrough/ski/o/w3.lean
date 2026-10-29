theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case red_S => exact match g with | .refl _ => sorry | .red_S .. => sorry | .par h1 h2 => sorry
  all_goals sorry
