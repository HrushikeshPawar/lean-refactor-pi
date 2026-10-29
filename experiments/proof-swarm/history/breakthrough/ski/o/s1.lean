theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g
  all_goals trace_state
  all_goals sorry
