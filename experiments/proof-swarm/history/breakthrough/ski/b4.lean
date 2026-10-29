theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> try obtain rfl := I_irreducible _ ‹_›
  all_goals try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
  all_goals try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
  all_goals econstructor <;> try (first | solve_by_elim (maxDepth := 8) [ParallelReduction.par, ParallelReduction.red_S, ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.refl] | (rw [And.comm]; solve_by_elim (maxDepth := 8) [ParallelReduction.par, ParallelReduction.red_S, ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.refl]))
  all_goals trace_state
  all_goals sorry
