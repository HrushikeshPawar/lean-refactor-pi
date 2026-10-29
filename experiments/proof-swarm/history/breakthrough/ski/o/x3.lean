theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case refl => exact g.casesOn sorry sorry sorry sorry sorry
  all_goals sorry
