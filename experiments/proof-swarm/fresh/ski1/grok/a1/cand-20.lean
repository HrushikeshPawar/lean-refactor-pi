theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac <;>
    grind [I_irreducible, Ka_irreducible, Sab_irreducible, ParallelReduction]
