theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c
  case refl => exact ⟨c, h2, .refl c⟩
  case par hl hr ihl ihr => rename_i l l' r r'
  all_goals cases h2 <;> first
    | exact ⟨_, .refl _, .refl _⟩
    | exact ⟨_, .refl _, .red_I _⟩
    | exact ⟨_, .refl _, .red_K ..⟩
    | exact ⟨_, .refl _, .red_S ..⟩
    | exact ⟨_, .refl _, .par hl hr⟩
    | (cases I_irreducible _ hl; exact ⟨_, .red_I _, hr⟩)
    | (obtain ⟨w, hw, rfl⟩ := Ka_irreducible _ _ hl; exact ⟨_, .red_K .., hw⟩)
    | (obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ hl
       exact ⟨_, .red_S .., .par (.par hu hr) (.par hv hr)⟩)
    | (rename_i a' b' ha hb; cases I_irreducible _ ha; exact ⟨_, hb, .red_I _⟩)
    | (rename_i a' b' ha hb; obtain ⟨w, hw, rfl⟩ := Ka_irreducible _ _ ha; exact ⟨_, hw, .red_K ..⟩)
    | (rename_i a' b' ha hb; obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ ha
       exact ⟨_, .par (.par hu hb) (.par hv hb), .red_S ..⟩)
    | (rename_i c1 c2 hcl hcr
       obtain ⟨d1, p1, q1⟩ := ihl hcl
       obtain ⟨d2, p2, q2⟩ := ihr hcr
       exact ⟨_, .par p1 p2, .par q1 q2⟩)
