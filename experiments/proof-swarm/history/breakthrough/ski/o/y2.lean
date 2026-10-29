theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · use y, g, .refl _
  all_goals cases g
  case' red_I.par => obtain rfl := I_irreducible _ ‹_›
  all_goals sorry
