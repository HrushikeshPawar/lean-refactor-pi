theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  all_goals try solve_by_elim (maxDepth := 4)
  trace_state
