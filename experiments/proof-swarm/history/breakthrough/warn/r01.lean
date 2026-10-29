lemma fundamental_theorem_of_variational_calculus' {f : Y → V}
    (μ : Measure Y) [IsFiniteMeasureOnCompacts μ] [μ.IsOpenPosMeasure]
    [OpensMeasurableSpace Y]
    (hf : Continuous f) (hg : ∀ g, IsTestFunction g → ∫ x, ⟪f x, g x⟫_ℝ ∂μ = 0) :
    f = 0 := by
  ext x
  by_contra hx
  have hc : Continuous (⟪f ·, f x⟫_ℝ) := by fun_prop
  have hp := lt_of_le_of_ne' real_inner_self_nonneg' $ mt inner_self_eq_zero'.mp hx
  choose b hs hb hd hn hx using exists_contDiff_tsupport_subset $ hc.continuousAt $ Ici_mem_nhds hp
  exact ((hd.continuous.mul hc).integral_pos_of_hasCompactSupport_nonneg_nonzero hb.mul_right (by
    intro y
    by_cases hy : b y = 0
    · simp [hy]
    · apply mul_nonneg (hn $ Set.mem_range_self y).1
      exact hs $ subset_closure hy) $ by
    rw [Pi.mul_apply, hx, one_mul]
    exact hp.ne').ne' $ by simpa only [inner_smul_right', Pi.mul_apply] using hg _ $ IsTestFunction.mk hd hb |>.smul_right contDiff_const