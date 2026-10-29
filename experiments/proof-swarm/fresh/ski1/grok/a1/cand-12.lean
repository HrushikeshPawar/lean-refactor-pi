theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac <;>
    grind [I_irreducible, Ka_irreducible, Sab_irreducible, ParallelReduction.refl,
      ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.red_S, ParallelReduction.par]
