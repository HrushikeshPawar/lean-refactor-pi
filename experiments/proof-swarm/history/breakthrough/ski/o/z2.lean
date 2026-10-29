theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · use y, g, .refl _
  all_goals cases g
  case' red_K.par => choose u hu h using Ka_irreducible _ _ ‹_›; subst h
  all_goals sorry
