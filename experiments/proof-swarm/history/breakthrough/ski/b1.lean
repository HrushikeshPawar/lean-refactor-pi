theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> cases g <;> first
    | exact ⟨_, ‹_›, .refl _⟩
    | exact ⟨_, .refl _, ‹_›⟩
    | skip
  all_goals trace_state
  all_goals sorry
