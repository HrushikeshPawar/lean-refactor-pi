theorem fiberwise_dist_lt_imp_dist_lt_unique_decoding_radius (i : Fin ℓ) (steps : ℕ)
    [NeZero steps] (h_i_add_steps : i.val + steps ≤ ℓ)
    (f : OracleFunction 𝔽q β (h_ℓ_add_R_rate := h_ℓ_add_R_rate) ⟨i, by omega⟩)
  (h_fw_dist_lt : fiberwiseClose 𝔽q β (h_ℓ_add_R_rate := h_ℓ_add_R_rate)
    (i := i) (steps := steps) (h_i_add_steps := h_i_add_steps) (f := f)) :
  hammingClose 𝔽q β (h_ℓ_add_R_rate := h_ℓ_add_R_rate) ⟨i, by omega⟩ f := by
  obtain ⟨g, -, hgmin⟩ : fiberwiseDistance 𝔽q β i steps h_i_add_steps f ∈ _ '' _ := sInf_mem (Set.univ_nonempty.image _)
  apply lt_of_le_of_lt
  · exact mul_le_mul_of_nonneg_left (distFromCode_le_dist_to_mem _ _ g.2) bot_le
  apply ENat.coe_lt_coe.2
  have := mul_le_mul_right (2 ^ steps) (le_of_lt_succ (hgmin ▸ ENat.coe_lt_coe.1 h_fw_dist_lt))
  unfold BBF_CodeDistance at this ⊢
  simp only [Nat.sub_mul, ← Nat.pow_add, ← Nat.sub_add_comm (fin_ℓ_steps_lt_ℓ_add_R i steps h_i_add_steps).le, Nat.add_sub_add_right, ← Nat.sub_add_comm h_i_add_steps, mul_assoc] at this
  apply lt_succ_of_le
  apply le_trans _ this
  apply Nat.mul_le_mul_left
  classical
  rw [Set.ncard_eq_toFinset_card', mul_comm]
  apply card_le_mul_card_image_of_maps_to
  · intro a ha
    exact Set.mem_toFinset.mpr ⟨a, rfl, (mem_filter.mp ha).2⟩
  intro b _
  exact (card_le_card_of_surjOn _ fun a ha => ⟨_, mem_univ _, (is_fiber_iff_generates_quotient_point 𝔽q β i steps h_i_add_steps a b).mp (mem_filter.mp ha).2.symm⟩).trans_eq (card_fin _)
