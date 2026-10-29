theorem interleaved_affine_gaps_imply_tensor_gaps
    (hC_proximityGapAffineLines : e_ε_correlatedAgreementAffineLinesNat
      (F := F) (A := A) (ι := ι) (C := MC) (e := e) (ε := ε))
    (h_interleaved_gaps : ∀ m : ℕ, m ≥ 1 →
      e_ε_correlatedAgreementAffineLinesNat (F := F)
        (A := InterleavedSymbol A (Fin m)) (ι := ι) (C := MC ^⋈ (Fin m)) e ε) :
    ∀ (ϑ : ℕ), (hϑ_gt_0 : ϑ > 0) → δ_ε_multilinearCorrelatedAgreement_Nat (F := F) (A := A)
      (ι := ι) (C := MC) (ϑ := ϑ) (e := e) (ε := ε) := by
  refine Nat.le_induction ?_ ?_
  · intro u hP
    convert hC_proximityGapAffineLines (u 0) (u 1) ?_ using 1
    · apply congrArg
      exact funext (Fin.forall_fin_two.mpr ⟨rfl, rfl⟩)
    simp +singlePass only [← prob_uniform_singleton_finFun_eq]
    simpa only [multilinearCombine₁_eq_affineLineEvaluation,
      ↓ENNReal.coe_natCast, Nat.cast_one, one_mul] using hP
  intro k _ ih u hP
  apply CA_split_rowwise_implies_CA
  apply h_interleaved_gaps _ Nat.one_le_two_pow
  apply (prob_R_star_gt_threshold MC u e ?_).trans_le
  · apply Pr_le_Pr_of_implies
    intro r hr
    apply correlatedAgreement_of_mem_R_star_tensor MC ih u ⟨r, hr⟩
  simpa only [← prob_split_last_uniform_sampling_of_finFun,
    multilinearCombine_affineComb_split_last_close, ← Fin.init_def,
    ← multilinearCombine_recursive_form, ENNReal.coe_mul,
    ENNReal.coe_natCast] using hP
