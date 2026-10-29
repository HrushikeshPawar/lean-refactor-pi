theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun h₁ h₂ =>
    let s {p q} (j : Join ParallelReduction p q) :=
      let ⟨d, h, h'⟩ := j; ⟨d, h', h⟩
    let r a := ⟨a, ParallelReduction.refl a, ParallelReduction.refl a⟩
    let ij {x i' x'} (hI : ParallelReduction I i') (hx : ParallelReduction x x') :
        Join ParallelReduction x (i' ⬝ x') :=
      ⟨x', hx, Eq.symm (I_irreducible i' hI) ▸ ParallelReduction.red_I x'⟩
    let kj {x head y'} (hK : ParallelReduction (K ⬝ x) head) (hy : ParallelReduction _ y') :=
      let ⟨x', hx, e⟩ := Ka_irreducible x head hK
      ⟨x', hx, Eq.symm e ▸ ParallelReduction.red_K x' y'⟩
    let sj {x y z head z'} (hS : ParallelReduction (S ⬝ x ⬝ y) head) (hz : ParallelReduction z z') :=
      let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y head hS
      ⟨x' ⬝ z' ⬝ (y' ⬝ z'),
        ParallelReduction.par (ParallelReduction.par hx hz) (ParallelReduction.par hy hz),
        Eq.symm e ▸ ParallelReduction.red_S x' y' z'⟩
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun _ {c} h => ⟨c, h, ParallelReduction.refl c⟩)
      (fun x h => match h with
        | .refl _ => ij (ParallelReduction.refl I) (ParallelReduction.refl x)
        | .red_I _ => r x
        | .par hI hx => ij hI hx)
      (fun x y h => match h with
        | .refl _ => kj (ParallelReduction.refl _) (ParallelReduction.refl _)
        | .red_K _ _ => r x
        | .par hK hy => kj hK hy)
      (fun x y z h => match h with
        | .refl _ => sj (ParallelReduction.refl _) (ParallelReduction.refl _)
        | .red_S _ _ _ => r (x ⬝ z ⬝ (y ⬝ z))
        | .par hS hz => sj hS hz)
      (fun {a a'} {b b'} ha hb iha ihb h => match h with
        | .refl _ => ⟨a' ⬝ b', ParallelReduction.refl _, ParallelReduction.par ha hb⟩
        | .red_I _ => s (ij ha hb)
        | .red_K _ _ => s (kj ha hb)
        | .red_S _ _ _ => s (sj ha hb)
        | .par h₁' h₂' =>
          let ⟨d₁, p₁, q₁⟩ := iha h₁'
          let ⟨d₂, p₂, q₂⟩ := ihb h₂'
          ⟨d₁ ⬝ d₂, ParallelReduction.par p₁ p₂, ParallelReduction.par q₁ q₂⟩)
      h₁ h₂
