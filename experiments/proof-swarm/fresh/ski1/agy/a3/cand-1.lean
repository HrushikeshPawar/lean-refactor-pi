theorem parallelReduction_diamond : Diamond ParallelReduction
  | _, _, _, .refl _, h2 => ⟨_, h2, .refl _⟩
  | _, _, _, h1, .refl _ => ⟨_, .refl _, h1⟩
  | _, _, _, .red_I a, .red_I _ => ⟨_, .refl _, .refl _⟩
  | _, _, _, .red_K a b, .red_K _ _ => ⟨_, .refl _, .refl _⟩
  | _, _, _, .red_S a b c, .red_S _ _ _ => ⟨_, .refl _, .refl _⟩
  | _, _, _, .red_I a, .par (.refl _) hb => ⟨_, hb, .red_I _⟩
  | _, _, _, .par (.refl _) hb, .red_I a => ⟨_, .red_I _, hb⟩
  | _, _, _, .par ha hb, .par ha' hb' =>
    let ⟨_, ha1, ha2⟩ := parallelReduction_diamond ha ha'
    let ⟨_, hb1, hb2⟩ := parallelReduction_diamond hb hb'
    ⟨_, .par ha1 hb1, .par ha2 hb2⟩
  | _, _, _, _, _ => by sorry
