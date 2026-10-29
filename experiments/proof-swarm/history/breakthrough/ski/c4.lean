theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> try obtain rfl := I_irreducible _ ‹_›
  all_goals try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
  all_goals try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
  all_goals try (rename_i ia ib _ _ e f
                 obtain ⟨_, h, i⟩ := ia e
                 obtain ⟨_, j, k⟩ := ib f
                 exact ⟨_, .par h j, .par i k⟩)
  all_goals econstructor <;> constructor
  any_goals apply ParallelReduction.red_S
  all_goals try solve_by_elim (maxDepth := 8) [ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.par, ParallelReduction.refl]
  all_goals trace_state
  all_goals sorry
