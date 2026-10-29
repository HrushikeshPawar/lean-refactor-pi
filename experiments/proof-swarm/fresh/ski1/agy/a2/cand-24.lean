theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I | red_K | red_S =>
    cases h2 with
    | par .. => sorry
    | _ => exact ⟨_, .refl _, by constructor⟩
  | par ha hb iha ihb => sorry
