theorem parallelReduction_diamond : Diamond ParallelReduction
  | _, _, _, .refl a, h2 => ⟨_, h2, .refl _⟩
  | _, _, _, h1, .refl a => ⟨_, .refl _, h1⟩
  | _, _, _, h1, h2 => sorry
