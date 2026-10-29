theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case refl => refine g.rec ?_ ?_ ?_ ?_ ?_ <;> sorry
  all_goals sorry
