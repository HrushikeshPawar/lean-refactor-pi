theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1
  induction h1 generalizing c with
  | refl => intro _ h2; exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S => sorry
  | par ha hb iha ihb => sorry
