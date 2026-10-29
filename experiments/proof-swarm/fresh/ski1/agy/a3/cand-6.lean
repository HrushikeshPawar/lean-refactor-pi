theorem parallelReduction_diamond : Diamond ParallelReduction
  | _, _, _, .refl _, h2 => ⟨_, h2, .refl _⟩
  | _, _, _, h1, .refl _ => ⟨_, .refl _, h1⟩
  | _, _, _, .red_I a, h2 => match h2 with
    | .refl _ => ⟨_, .refl _, .red_I _⟩
    | .red_I _ => ⟨_, .refl _, .refl _⟩
    | .par hI ha => (I_irreducible _ hI) ▸ ⟨_, ha, .red_I _⟩
  | _, _, _, .red_K a b, h2 => match h2 with
    | .refl _ => ⟨_, .refl _, .red_K _ _⟩
    | .red_K _ _ => ⟨_, .refl _, .refl _⟩
    | .par hKa hb =>
      let ⟨a', ha, hu⟩ := Ka_irreducible a _ hKa
      ⟨_, ha, hu ▸ .red_K a' _⟩
  | _, _, _, .red_S a b c, h2 => match h2 with
    | .refl _ => ⟨_, .refl _, .red_S _ _ _⟩
    | .red_S _ _ _ => ⟨_, .refl _, .refl _⟩
    | .par hSab hc =>
      let ⟨a', b', ha, hb, hu⟩ := Sab_irreducible a b _ hSab
      ⟨_, .par (.par ha hc) (.par hb hc), hu ▸ .red_S a' b' _⟩
  | _, _, _, .par ha hb, h2 => match h2 with
    | .refl _ => ⟨_, .refl _, .par ha hb⟩
    | .red_I _ => (I_irreducible _ ha) ▸ ⟨_, .red_I _, hb⟩
    | .red_K a b =>
      let ⟨a', ha', hu⟩ := Ka_irreducible a _ ha
      ⟨_, hu ▸ .red_K a' _, ha'⟩
    | .red_S a b c =>
      let ⟨a', b', ha', hb', hu⟩ := Sab_irreducible a b _ ha
      ⟨_, hu ▸ .red_S a' b' _, .par (.par ha' hb) (.par hb' hb)⟩
    | .par ha' hb' =>
      let ⟨_, ha1, ha2⟩ := parallelReduction_diamond ha ha'
      let ⟨_, hb1, hb2⟩ := parallelReduction_diamond hb hb'
      ⟨_, .par ha1 hb1, .par ha2 hb2⟩
