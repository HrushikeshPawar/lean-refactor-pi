theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c <;> cases h2 <;>
    aesop (add safe I_irreducible, safe K_irreducible, safe S_irreducible,
      safe Ka_irreducible, safe Sab_irreducible, safe cases ParallelReduction)
