theorem parallelReduction_diamond : Diamond ParallelReduction := by
  let rec J {a b c} (h1 : a ⭢ₚ b) (h2 : a ⭢ₚ c) : Join ParallelReduction b c := by
    cases h1 with
    | refl => exact ⟨c, h2, .refl _⟩
    | red_I _ =>
      cases h2 with
      | refl => exact ⟨b, .refl _, .red_I _⟩
      | red_I => exact ⟨b, .refl _, .refl _⟩
      | par hi hu => cases I_irreducible _ hi; exact ⟨_, hu, .red_I _⟩
    | red_K _ _ =>
      cases h2 with
      | refl => exact ⟨b, .refl _, .red_K _ _⟩
      | red_K => exact ⟨b, .refl _, .refl _⟩
      | par hk _ => obtain ⟨u, hu, rfl⟩ := Ka_irreducible _ _ hk; exact ⟨u, hu, .red_K _ _⟩
    | red_S _ _ _ =>
      cases h2 with
      | refl => exact ⟨b, .refl _, .red_S _ _ _⟩
      | red_S => exact ⟨b, .refl _, .refl _⟩
      | par hs hw =>
        obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ hs
        exact ⟨_, .par (.par hu hw) (.par hv hw), .red_S _ _ _⟩
    | par ha hb =>
      match h2 with
      | .refl _ => exact ⟨_, .refl _, .par ha hb⟩
      | .par hc hd =>
        obtain ⟨x, xl, xr⟩ := J ha hc
        obtain ⟨y, yl, yr⟩ := J hb hd
        exact ⟨x ⬝ y, .par xl yl, .par xr yr⟩
      | .red_I _ | .red_K _ _ | .red_S _ _ _ =>
        obtain ⟨z, zl, zr⟩ := J h2 (.par ha hb)
        exact ⟨z, zr, zl⟩
  termination_by sizeOf h1
  exact J
