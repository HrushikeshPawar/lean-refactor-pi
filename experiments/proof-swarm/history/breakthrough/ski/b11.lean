theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> try obtain rfl := I_irreducible _ ‹_›
  all_goals try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
  all_goals try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
  all_goals first
    | (refine ⟨_, ?_, .red_S ..⟩ <;> solve_by_elim (maxDepth := 8) [ParallelReduction.par, ParallelReduction.refl])
    | (refine ⟨_, .red_S .., ?_⟩ <;> solve_by_elim (maxDepth := 8) [ParallelReduction.par, ParallelReduction.refl])
    | (econstructor <;> solve_by_elim [ParallelReduction.par, ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.red_S, ParallelReduction.refl])
    | (rename_i ia ib _ _ e f
       obtain ⟨_, h, i⟩ := ia e
       obtain ⟨_, j, k⟩ := ib f
       exact ⟨_, .par h j, .par i k⟩)
