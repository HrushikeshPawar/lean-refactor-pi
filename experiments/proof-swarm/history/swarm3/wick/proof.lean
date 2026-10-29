lemma ι_timeOrderF_superCommuteF_eq_time {φ ψ : 𝓕.CrAnFieldOp}
    (hφψ : crAnTimeOrderRel φ ψ) (hψφ : crAnTimeOrderRel ψ φ) (a b : 𝓕.FieldOpFreeAlgebra) :
    ι 𝓣ᶠ(a * [ofCrAnOpF φ, ofCrAnOpF ψ]ₛF * b) =
    ι ([ofCrAnOpF φ, ofCrAnOpF ψ]ₛF * 𝓣ᶠ(a * b)) := by
  let C := [ofCrAnOpF φ, ofCrAnOpF ψ]ₛF
  let T := ι.toLinearMap ∘ₗ @timeOrderF 𝓕
  let m := (LinearMap.mul ℂ 𝓕.FieldOpFreeAlgebra).compr₂ T
  apply LinearMap.congr_fun₂ (f := m ∘ₗ LinearMap.mulRight ℂ C) (g := m.compr₂ (LinearMap.mulLeft ℂ (ι C)))
  apply LinearMap.ext_basis ofCrAnListFBasis ofCrAnListFBasis
  intro xs ys
  simp only [ofListBasis_eq_ofList]
  dsimp [m, T]
  have H := fun l h => congrArg ofCrAnListF (insertionSort_of_eq_list crAnTimeOrderRel φ xs l ys h)
  have H₀ := congrArg ofCrAnListF (insertionSort_of_takeWhile_filter crAnTimeOrderRel φ xs ys)
  simp only [ofCrAnListF_append] at H H₀
  have H₁ := H [φ, ψ] (by simp [*])
  have H₂ := H [ψ, φ] (by simp [*])
  simp only [List.append_assoc, List.cons_append, List.nil_append] at H₁ H₂
  rw [mul_assoc] at H₁ H₂ H₀
  have HC := superCommuteF_ofCrAnListF_ofCrAnListF [φ] [ψ]
  simp only [ofCrAnListF_singleton, List.singleton_append] at HC
  conv_lhs =>
    conv in timeOrderF _ =>
      unfold C
      rw [HC]
      simp only [mul_sub, sub_mul, mul_smul_comm, smul_mul_assoc, map_sub, map_smul,
        ← ofCrAnListF_append, List.append_assoc, List.cons_append, List.nil_append,
        timeOrderF_ofCrAnListF]
      rw [← crAnTimeOrderSign_swap_eq_time hφψ hψφ, crAnTimeOrderList,
        crAnTimeOrderList, H₁, H₂, smul_comm, ← smul_sub,
        ← smul_mul_assoc, ← mul_smul_comm,
        ← sub_mul, ← mul_sub, ← HC]
    rw [map_smul, map_mul, map_mul,
      Subalgebra.mem_center_iff.mp (ι_superCommuteF_ofCrAnOpF_ofCrAnOpF_mem_center φ ψ),
      mul_assoc, ← map_mul, ← H₀]
  conv_rhs => rw [← ofCrAnListF_append, timeOrderF_ofCrAnListF, map_smul]
  by_cases hq : 𝓕.crAnStatistics φ = 𝓕.crAnStatistics ψ
  · rw [crAnTimeOrderSign, Wick.koszulSign_eq_rel_eq_stat _ _ hφψ hψφ hq.symm,
      Algebra.mul_smul_comm]
    rfl
  · simp only [C, ι_superCommuteF_of_diff_statistic hq, zero_mul, smul_zero]
