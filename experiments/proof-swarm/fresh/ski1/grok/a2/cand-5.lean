theorem parallelReduction_diamond : Diamond ParallelReduction := by
  let rec J : Diamond ParallelReduction := fun {a b c} h1 h2 => by
    cases h1 with
    | refl => exact ⟨c, h2, .refl _⟩
    | red_I u =>
      cases h2 with
      | refl => exact ⟨u, .refl _, .red_I _⟩
      | red_I => exact ⟨u, .refl _, .refl _⟩
      | par hi hu => cases I_irreducible _ hi; exact ⟨_, hu, .red_I _⟩
    | red_K u _ =>
      cases h2 with
      | refl => exact ⟨u, .refl _, .red_K _ _⟩
      | red_K => exact ⟨u, .refl _, .refl _⟩
      | par hk _ => obtain ⟨u', hu, rfl⟩ := Ka_irreducible .. hk; exact ⟨u', hu, .red_K _ _⟩
    | red_S _ _ _ =>
      cases h2 with
      | refl => exact ⟨_, .refl _, .red_S ..⟩
      | red_S => exact ⟨_, .refl _, .refl _⟩
      | par hs hw =>
        obtain ⟨u', v', hu, hv, rfl⟩ := Sab_irreducible .. hs
        exact ⟨_, .par (.par hu hw) (.par hv hw), .red_S ..⟩
    | par ha hb =>
      cases h2 with
      | refl => exact ⟨_, .refl _, .par ha hb⟩
      | par hc hd =>
        obtain ⟨x, xl, xr⟩ := J ha hc
        obtain ⟨y, yl, yr⟩ := J hb hd
        exact ⟨x ⬝ y, .par xl yl, .par xr yr⟩
      | red_I | red_K | red_S =>
        obtain ⟨z, zl, zr⟩ := J h2 (.par ha hb)
        exact ⟨z, zr, zl⟩
    termination_by h1
  exact J
