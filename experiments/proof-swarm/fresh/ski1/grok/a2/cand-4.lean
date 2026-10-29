theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c <;> cases h2 <;>
    aesop (add safe I_irreducible) (add safe Ka_irreducible) (add safe Sab_irreducible)
