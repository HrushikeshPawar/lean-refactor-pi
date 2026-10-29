lemma time_deriv_time_deriv_electricField_of_isExtrema {A : ElectromagneticPotential d}
    {𝓕 : FreeSpace}
    (hA : ContDiff ℝ ∞ A) (J : LorentzCurrentDensity d)
    (hJ : ContDiff ℝ ∞ J) (h : IsExtrema 𝓕 A J)
    (t : Time) (x : Space d) (i : Fin d) :
    ∂ₜ (∂ₜ (A.electricField 𝓕.c · x i)) t =
      𝓕.c ^ 2 * ∑ j, (∂[j] (∂[j] (A.electricField 𝓕.c t · i)) x) -
      𝓕.c ^ 2 / 𝓕.ε₀ * ∂[i] (J.chargeDensity 𝓕.c t ·) x -
      𝓕.c ^ 2 * 𝓕.μ₀ * ∂ₜ (J.currentDensity 𝓕.c · x i) t := by
  have hA3 : ContDiff ℝ 3 A := hA.of_le ENat.LEInfty.out
  have hJd := hJ.differentiable (by decide)
  have hEs j := electricField_apply_contDiff_space (i := j) (n := 2) (c := 𝓕.c) hA3 t
  have hEd j := Space.deriv_differentiable (hEs j)
  have hB := magneticFieldMatrix_contDiff A (n := 2) (c := 𝓕.c) hA3
  conv_lhs =>
    arg 1
    ext
    rw [Time.deriv_euclid (electricField_differentiable_time (hA.of_le ENat.LEInfty.out) x),
      time_deriv_electricField_of_isExtrema hA J hJ h]
  have gauss := congrArg (fderiv ℝ · x (Space.basis i))
    (funext fun y => ((isExtrema_iff_gauss_ampere_magneticFieldMatrix hA J hJ).mp h t y).1)
  unfold Space.div at gauss
  simp only [div_eq_mul_inv,
    fderiv_fun_sum (fun j _ => hEd j j x),
    fderiv_mul_const (LorentzCurrentDensity.chargeDensity_differentiable_space
      hJd t x),
    _root_.sum_apply, _root_.smul_apply, smul_eq_mul,
    ← Space.deriv_eq_fderiv_basis] at gauss
  rw [Time.deriv_eq, (((HasFDerivAt.fun_sum
    (fun j _ => (Space.space_deriv_differentiable_time (hB (j,i)) x t).hasFDerivAt)).const_mul _).fun_sub
    ((LorentzCurrentDensity.currentDensity_apply_differentiable_time
      hJd x i t).hasFDerivAt.const_mul _)).fderiv]
  have hc := div_mul_cancel₀ (1 / 𝓕.ε₀) 𝓕.μ₀_ne_zero
  rw [div_div] at hc
  simp only [_root_.sub_apply, _root_.smul_apply,
    smul_eq_mul, _root_.sum_apply, ← Time.deriv_eq,
    Space.time_deriv_comm_space_deriv (hB _), time_deriv_magneticFieldMatrix A (hA.of_le ENat.LEInfty.out),
    fun_deriv_sub _ _ (hEd i _) (hEd _ i), Space.deriv_commute (v := i) _ (hEs _),
    Finset.sum_sub_distrib, gauss, FreeSpace.c_sq, hc]
  ring
