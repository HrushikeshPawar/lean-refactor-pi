theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h₁ h₂
  induction h₁ generalizing c with
  | red_I a => cases h₂ <;> [trace_state; trace_state; trace_state]
  | refl | red_K | red_S | par => sorry
