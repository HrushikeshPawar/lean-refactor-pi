theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c <;> cases h2 <;>
    try (first | exact ⟨_, .refl _, by assumption⟩ | exact ⟨_, by assumption, .refl _⟩ | exact ⟨_, .refl _, .refl _⟩)
  all_goals sorry
