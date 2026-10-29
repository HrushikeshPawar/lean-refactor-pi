theorem parallelReduction_diamond : Diamond ParallelReduction := by
  unfold Diamond Join
  grind [I_irreducible, Ka_irreducible, Sab_irreducible, ParallelReduction.refl,
    ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.red_S, ParallelReduction.par]
