theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c <;> cases h2 <;>
    grind [I_irreducible, K_irreducible, Ka_irreducible, S_irreducible, Sa_irreducible, Sab_irreducible]
