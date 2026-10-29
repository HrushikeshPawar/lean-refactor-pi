theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y <;> rcases g with _|_|_|_|⟨_,_⟩
