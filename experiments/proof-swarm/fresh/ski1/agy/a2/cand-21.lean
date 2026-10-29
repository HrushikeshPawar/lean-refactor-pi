theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1 h2
  induction h1 generalizing c with
  | refl => ⟨_, h2, .refl _⟩
  | red_I => sorry
  | red_K => sorry
  | red_S => sorry
  | par ha hb iha ihb => sorry
