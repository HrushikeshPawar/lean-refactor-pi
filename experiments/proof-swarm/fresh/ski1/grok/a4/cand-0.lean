theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c with
  | refl _ => exact ⟨c, h2, .refl c⟩
  | red_I x =>
    cases h2 with
    | refl => exact ⟨x, .refl x, .red_I x⟩
    | red_I => exact ⟨x, .refl x, .refl x⟩
    | par h hx =>
      rename_i a' x'
      cases I_irreducible a' h
      exact ⟨x', hx, .red_I x'⟩
  | red_K x y =>
    cases h2 with
    | refl => exact ⟨x, .refl x, .red_K x y⟩
    | red_K => exact ⟨x, .refl x, .refl x⟩
    | par hp hy =>
      rename_i p y'
      obtain ⟨x', hx, rfl⟩ := Ka_irreducible x p hp
      exact ⟨x', hx, .red_K x' y'⟩
  | red_S x y z =>
    cases h2 with
    | refl => exact ⟨x ⬝ z ⬝ (y ⬝ z), .refl _, .red_S x y z⟩
    | red_S => exact ⟨x ⬝ z ⬝ (y ⬝ z), .refl _, .refl _⟩
    | par hp hz =>
      rename_i p z'
      obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible x y p hp
      exact ⟨x' ⬝ z' ⬝ (y' ⬝ z'), .par (.par hx hz) (.par hy hz), .red_S x' y' z'⟩
  | par hl hr ihl ihr =>
    rename_i l l' r r'
    cases h2 with
    | refl => exact ⟨l' ⬝ r', .refl _, .par hl hr⟩
    | red_I =>
      cases I_irreducible l' hl
      exact ⟨r', .red_I r', hr⟩
    | red_K =>
      obtain ⟨x', hx, rfl⟩ := Ka_irreducible c l' hl
      exact ⟨x', .red_K x' r', hx⟩
    | red_S x y z =>
      obtain ⟨x', y', hx, hy, rfl⟩ := Sab_irreducible x y l' hl
      exact ⟨x' ⬝ r' ⬝ (y' ⬝ r'), .red_S x' y' r', .par (.par hx hr) (.par hy hr)⟩
    | par hc1 hc2 =>
      rename_i c1 c2
      obtain ⟨d1, hd1, hd1'⟩ := ihl hc1
      obtain ⟨d2, hd2, hd2'⟩ := ihr hc2
      exact ⟨d1 ⬝ d2, .par hd1 hd2, .par hd1' hd2'⟩
