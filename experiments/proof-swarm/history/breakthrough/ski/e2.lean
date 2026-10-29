theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> try obtain rfl := I_irreducible _ ‹_›
  all_goals try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
  all_goals try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
  all_goals try (rename_i ia ib _ _ e f
                 obtain ⟨_, h, i⟩ := ia e
                 obtain ⟨_, j, k⟩ := ib f
  all_goals sorry
