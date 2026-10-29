theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  case refl.refl | refl.red_I | refl.red_K | refl.red_S | refl.par =>
    use c, hac, .refl _
  case red_I.refl => exact ⟨_, .refl _, .red_I _⟩
  case red_I.red_I => exact ⟨_, .refl _, .refl _⟩
  case red_K.refl => exact ⟨_, .refl _, .red_K ..⟩
  case red_K.red_K => exact ⟨_, .refl _, .refl _⟩
  case red_S.refl => exact ⟨_, .refl _, .red_S ..⟩
  case red_S.red_S => exact ⟨_, .refl _, .refl _⟩
  case par.refl => exact ⟨_, .refl _, .par ‹_› ‹_›⟩
  case red_I.par | par.red_I =>
    cases I_irreducible _ ‹_›
    first | exact ⟨_, ‹_›, .red_I _⟩ | exact ⟨_, .red_I _, ‹_›⟩
  case red_K.par | par.red_K =>
    rcases Ka_irreducible _ _ ‹_› with ⟨u, hu, rfl⟩
    first | use u, hu, .red_K .. | use u, .red_K .., hu
  case red_S.par | par.red_S =>
    rcases Sab_irreducible _ _ _ ‹_› with ⟨u, v, hu, hv, rfl⟩
    first | exact ⟨_, .red_S .., .par (.par hu ‹_›) (.par hv ‹_›)⟩ | exact ⟨_, .par (.par hu ‹_›) (.par hv ‹_›), .red_S ..⟩
  case par.par _ _ _ _ _ _ ix iy _ _ h k =>
    rcases ix h with ⟨p, a1, a2⟩
    rcases iy k with ⟨q, b1, b2⟩
    use p ⬝ q, .par a1 b1, .par a2 b2
