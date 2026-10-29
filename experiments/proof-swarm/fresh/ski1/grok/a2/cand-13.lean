theorem parallelReduction_diamond : Diamond ParallelReduction := by
  let rec J : Diamond ParallelReduction := fun {a b c} h1 h2 => by
    cases h1 with
    | refl => use c, h2, .refl _
    | red_I u =>
      cases h2 with
      | refl => use u, .refl _, .red_I _
      | red_I => use u, .refl _, .refl _
      | par i x => cases I_irreducible _ i; exact ⟨_, x, .red_I _⟩
    | red_K u _ =>
      cases h2 with
      | refl => use u, .refl _, .red_K ..
      | red_K => use u, .refl _, .refl _
      | par k _ => obtain ⟨u', p, rfl⟩ := Ka_irreducible _ _ k; use u', p, .red_K ..
    | red_S _ _ _ =>
      cases h2 with
      | refl => exact ⟨_, .refl _, .red_S ..⟩
      | red_S => exact ⟨_, .refl _, .refl _⟩
      | par s z =>
        obtain ⟨u, v, p, q, rfl⟩ := Sab_irreducible _ _ _ s
        exact ⟨_, .par (.par p z) (.par q z), .red_S ..⟩
    | par p q =>
      cases h2 with
      | refl => exact ⟨_, .refl _, .par p q⟩
      | par p' q' =>
        obtain ⟨x, xl, xr⟩ := J p p'
        obtain ⟨y, yl, yr⟩ := J q q'
        use x ⬝ y, .par xl yl, .par xr yr
      | red_I u => obtain ⟨z, l, r⟩ := J (.red_I u) (.par p q); use z, r, l
      | red_K u v => obtain ⟨z, l, r⟩ := J (.red_K u v) (.par p q); use z, r, l
      | red_S u v w => obtain ⟨z, l, r⟩ := J (.red_S u v w) (.par p q); use z, r, l
  termination_by sizeOf h1
  decreasing_by all_goals decreasing_tactic
  exact J
