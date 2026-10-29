lemma fundamental_theorem_of_variational_calculus' {f : Y → V}
    (μ : Measure Y) [IsFiniteMeasureOnCompacts μ] [μ.IsOpenPosMeasure]
    [OpensMeasurableSpace Y]
    (hf : Continuous f) (hg : ∀ g, IsTestFunction g → ∫ x, ⟪f x, g x⟫_ℝ ∂μ = 0) :
    f = 0 := by
  ext x
  by_contra hx
  have hc : Continuous (⟪f ·, f x⟫_ℝ) := by fun_prop
  have hp := real_inner_self_nonneg'.lt_of_ne' $ inner_self_eq_zero'.not.2 hx
  choose b hs hb hd hn hx using exists_contDiff_tsupport_subset $ hc.continuousAt $ Ici_mem_nhds hp
  refine ((hd.continuous.mul hc).integral_pos_of_hasCompactSupport_nonneg_nonzero (μ := μ) hb.mul_right
      ?_ (mul_ne_zero (hx.trans_ne one_ne_zero) hp.ne')).ne'
      (by simpa only [inner_smul_right', Pi.mul_apply] using
        hg _ $ IsTestFunction.mk hd hb |>.smul_right contDiff_const)
  intro y
  by_cases hy : b y = 0
  · exact?
  · exact?
