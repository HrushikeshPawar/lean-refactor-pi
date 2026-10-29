theorem parallelReduction_diamond : Diamond ParallelReduction :=
  let rec J : Diamond ParallelReduction := fun {a b c} h1 h2 =>
    match h1, h2 with
    | .refl _, h => ⟨c, h, .refl _⟩
    | h, .refl _ => ⟨b, .refl _, h⟩
    | .red_I _, .red_I _ => ⟨_, .refl _, .refl _⟩
    | .red_K _ _, .red_K _ _ => ⟨_, .refl _, .refl _⟩
    | .red_S _ _ _, .red_S _ _ _ => ⟨_, .refl _, .refl _⟩
    | .red_I _, .par hI h => by cases I_irreducible _ hI; exact ⟨_, h, .red_I _⟩
    | .par hI h, .red_I _ => by cases I_irreducible _ hI; exact ⟨_, .red_I _, h⟩
    | .red_K _ _, .par hK _ => by obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hK; exact ⟨a', ha, .red_K _ _⟩
    | .par hK _, .red_K _ _ => by obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ hK; exact ⟨a', .red_K _ _, ha⟩
    | .red_S _ _ _, .par hS hc => by
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hS
      exact ⟨_, .par (.par ha hc) (.par hb hc), .red_S _ _ _⟩
    | .par hS hc, .red_S _ _ _ => by
      obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ hS
      exact ⟨_, .red_S _ _ _, .par (.par ha hc) (.par hb hc)⟩
    | .par ha hb, .par hc hd =>
      let ⟨x, hx, hx'⟩ := J ha hc
      let ⟨y, hy, hy'⟩ := J hb hd
      ⟨x ⬝ y, .par hx hy, .par hx' hy'⟩
  J
