theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro h1 h2
  induction h1 with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S => sorry
  | par ha hb iha ihb => sorry
