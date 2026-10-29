theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun {a b c} h₁ h₂ =>
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun a {c} h => ⟨c, h, ParallelReduction.refl c⟩)
      (fun x {c} h =>
        match h with
        | .refl _ => ⟨x, ParallelReduction.refl x, ParallelReduction.red_I x⟩
        | .red_I _ => ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩
        | @ParallelReduction.par _ i' _ x' hI hx =>
          ⟨x', hx, Eq.symm (I_irreducible i' hI) ▸ ParallelReduction.red_I x'⟩)
      (fun x y {c} h =>
        match h with
        | .refl _ => ⟨x, ParallelReduction.refl x, ParallelReduction.red_K x y⟩
        | .red_K _ _ => ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩
        | @ParallelReduction.par _ head _ y' hK hy =>
          let ⟨x', hx, e⟩ := Ka_irreducible x head hK
          ⟨x', hx, Eq.symm e ▸ ParallelReduction.red_K x' y'⟩)
      (fun x y z {c} h =>
        match h with
        | .refl _ => ⟨x ⬝ z ⬝ (y ⬝ z), ParallelReduction.refl _, ParallelReduction.red_S x y z⟩
        | .red_S _ _ _ => ⟨x ⬝ z ⬝ (y ⬝ z), ParallelReduction.refl _, ParallelReduction.refl _⟩
        | @ParallelReduction.par _ head _ z' hS hz =>
          let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y head hS
          ⟨x' ⬝ z' ⬝ (y' ⬝ z'),
            ParallelReduction.par (ParallelReduction.par hx hz) (ParallelReduction.par hy hz),
            Eq.symm e ▸ ParallelReduction.red_S x' y' z'⟩)
      (fun {a a'} {b b'} ha hb iha ihb {c} h =>
        match h with
        | .refl _ => ⟨a' ⬝ b', ParallelReduction.refl _, ParallelReduction.par ha hb⟩
        | .red_I _ =>
          ⟨b', Eq.symm (I_irreducible a' ha) ▸ ParallelReduction.red_I b', hb⟩
        | .red_K x _ =>
          let ⟨x', hx, e⟩ := Ka_irreducible x a' ha
          ⟨x', Eq.symm e ▸ ParallelReduction.red_K x' b', hx⟩
        | .red_S x y _ =>
          let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y a' ha
          ⟨x' ⬝ b' ⬝ (y' ⬝ b'),
            Eq.symm e ▸ ParallelReduction.red_S x' y' b',
            ParallelReduction.par (ParallelReduction.par hx hb) (ParallelReduction.par hy hb)⟩
        | .par h₁' h₂' =>
          let ⟨d₁, p₁, q₁⟩ := iha h₁'
          let ⟨d₂, p₂, q₂⟩ := ihb h₂'
          ⟨d₁ ⬝ d₂, ParallelReduction.par p₁ p₂, ParallelReduction.par q₁ q₂⟩)
      h₁ h₂
