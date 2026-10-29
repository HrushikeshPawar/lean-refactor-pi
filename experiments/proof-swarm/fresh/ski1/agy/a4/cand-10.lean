theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro x y z h1
  induction h1 generalizing z
  · intro h2; exact ⟨_, h2, .refl _⟩
  all_goals
    intro h2
    cases h2
    any_goals exact ⟨_, .refl _, by constructor <;> try assumption⟩
