theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro _ _ c h1 h2
  induction h1 generalizing c with
  | refl => exact ⟨_, h2, .refl _⟩
  | red_I =>
    cases h2 with
    | par .refl ha => exact ⟨_, ha, .red_I _⟩
    | _ => exact ⟨_, .refl _, by constructor⟩
  | red_K => sorry
  | red_S => sorry
  | par ha hb iha ihb => sorry
