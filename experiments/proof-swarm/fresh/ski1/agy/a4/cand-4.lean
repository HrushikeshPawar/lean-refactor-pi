theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab
  induction hab generalizing c <;> intro hac <;> cases hac <;> try aesop
