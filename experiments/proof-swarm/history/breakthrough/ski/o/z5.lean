theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · use y, g, .refl _
  all_goals cases g
  case' red_S.par => choose u v hu hv h using Sab_irreducible _ _ _ ‹_›
  all_goals sorry
