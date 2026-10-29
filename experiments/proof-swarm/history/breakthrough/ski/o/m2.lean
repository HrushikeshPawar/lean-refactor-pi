theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · use y, g, .refl _
  all_goals cases g
  case red_I.par | par.red_I | red_K.par | par.red_K =>
    sorry
  case red_S.par | par.red_S =>
    sorry
  all_goals sorry
