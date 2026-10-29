theorem parallelReduction_diamond : Diamond ParallelReduction := by
  exact ⟨(ix h).1 ⬝ (iy k).1, par (ix h).2.1 (iy k).2.1, par (ix h).2.2 (iy k).2.2⟩
