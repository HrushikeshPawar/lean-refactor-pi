import Physlib.Electromagnetism.Dynamics.IsExtrema
namespace Electromagnetism
open Module realLorentzTensor
open TensorSpecies
open Tensor ContDiff
namespace ElectromagneticPotential
open TensorSpecies
open Tensor
open SpaceTime
open TensorProduct
open minkowskiMatrix
open InnerProductSpace
open Lorentz.Vector
open Time Space
attribute [-simp] Fintype.sum_sum_type
attribute [-simp] Nat.succ_eq_add_one
variable {d : ℕ}
set_option Elab.async false in
#count_heartbeats in
lemma tt_test {A : ElectromagneticPotential d}
    {𝓕 : FreeSpace}
    (hA : ContDiff ℝ ∞ A) (J : LorentzCurrentDensity d)
    (hJ : ContDiff ℝ ∞ J) (h : IsExtrema 𝓕 A J)
    (t : Time) (x : Space d) (i : Fin d) :
    ∂ₜ (∂ₜ (A.electricField 𝓕.c · x i)) t =
      𝓕.c ^ 2 * ∑ j, (∂[j] (∂[j] (A.electricField 𝓕.c t · i)) x) -
      𝓕.c ^ 2 / 𝓕.ε₀ * ∂[i] (J.chargeDensity 𝓕.c t ·) x -
      𝓕.c ^ 2 * 𝓕.μ₀ * ∂ₜ (J.currentDensity 𝓕.c · x i) t := by
  have hA3 : ContDiff ℝ 3 A := hA.of_le ENat.LEInfty.out
  have hA2 : ContDiff ℝ 2 A := hA.of_le ENat.LEInfty.out
  have hJd := hJ.differentiable (by decide)
  have hEs j := electricField_apply_contDiff_space (i := j) (n := 2) (c := 𝓕.c) hA3 t
  have hEd j := Space.deriv_differentiable (hEs j)
  have hB j := magneticFieldMatrix_contDiff A (n := 2) (c := 𝓕.c) hA3 (j,i)
  conv_lhs =>
    arg 1
    ext s
    rw [Time.deriv_euclid (electricField_differentiable_time hA2 x),
      time_deriv_electricField_of_isExtrema hA J hJ h]
  have f j := Space.time_deriv_comm_space_deriv (i := j) (hB j) t x
  have ds j := Space.deriv_sub (u := j) _ _ (hEd i j) (hEd j i)
  have dc j := Space.deriv_commute (u := j) (v := i) _ (hEs j)
  simp only [time_deriv_magneticFieldMatrix A hA2, ← Pi.sub_apply, ds, dc] at f
  have gauss := congrArg (fun k : Space d → ℝ => fderiv ℝ k x (Space.basis i))
    (funext fun y => ((isExtrema_iff_gauss_ampere_magneticFieldMatrix hA J hJ).mp h t y).1)
  unfold Space.div at gauss
  simp only [div_eq_mul_inv,
    fderiv_fun_sum (fun j _ => (hEd j j).differentiableAt),
    fderiv_mul_const (LorentzCurrentDensity.chargeDensity_differentiable_space
      hJd t).differentiableAt,
    ContinuousLinearMap.sum_apply, ContinuousLinearMap.smul_apply, smul_eq_mul,
    ← Space.deriv_eq_fderiv_basis] at gauss
  conv_lhs =>
    rw [Time.deriv_eq, (((HasFDerivAt.fun_sum
      (fun j _ => (Space.space_deriv_differentiable_time (hB j) x t).hasFDerivAt)).const_mul _).fun_sub
      ((LorentzCurrentDensity.currentDensity_apply_differentiable_time
        hJd x i t).hasFDerivAt.const_mul _)).fderiv]
    simp only [ContinuousLinearMap.sub_apply, ContinuousLinearMap.smul_apply,
      smul_eq_mul, ContinuousLinearMap.sum_apply, ← Time.deriv_eq]
  simp_rw [f, Pi.sub_apply]
  rw [Finset.sum_sub_distrib, gauss]
  have hc := div_mul_cancel₀ (1 / 𝓕.ε₀) (FreeSpace.μ₀_ne_zero 𝓕)
  rw [div_div, ← FreeSpace.c_sq] at hc
  rw [hc, FreeSpace.c_sq]
  sorry
