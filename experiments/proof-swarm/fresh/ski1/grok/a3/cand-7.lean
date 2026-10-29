theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun h₁ h₂ =>
    let J {u v w} (p : ParallelReduction u w) (q : ParallelReduction v w) :
        Join ParallelReduction u v := ⟨w, p, q⟩
    let s {p q} (j : Join ParallelReduction p q) : Join ParallelReduction q p :=
      let ⟨_, u, v⟩ := j; J v u
    let rr a := J (ParallelReduction.refl a) (ParallelReduction.refl a)
    let ij {i' x'} (hI : ParallelReduction I i') (hx : ParallelReduction _ x') :=
      J hx (Eq.symm (I_irreducible i' hI) ▸ ParallelReduction.red_I x')
    let kj {x head y'} (hK : ParallelReduction (K ⬝ x) head) :=
      let ⟨x', hx, e⟩ := Ka_irreducible x head hK
      J hx (e.symm ▸ ParallelReduction.red_K x' y')
    let p3 hx hy hz := ParallelReduction.par (ParallelReduction.par hx hz) (ParallelReduction.par hy hz)
    let sj {x y head z'} (hS : ParallelReduction (S ⬝ x ⬝ y) head) (hz : ParallelReduction _ z') :=
      let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y head hS
      J (p3 hx hy hz) (e.symm ▸ ParallelReduction.red_S x' y' z')
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun _ {c} h => J h (ParallelReduction.refl c))
      (fun x {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.red_I x)
        | .red_I _ => rr x
        | .par hI hx => ij hI hx)
      (fun x y {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.red_K x y)
        | .red_K _ _ => rr x
        | .par hK _ => kj hK)
      (fun x y z {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.red_S x y z)
        | .red_S _ _ _ => rr (x ⬝ z ⬝ (y ⬝ z))
        | .par hS hz => sj hS hz)
      (fun {a a'} {b b'} ha hb iha ihb {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.par ha hb)
        | .red_I _ => s (ij ha hb)
        | .red_K _ _ => s (kj ha)
        | .red_S _ _ _ => s (sj ha hb)
        | .par h₁' h₂' =>
          let ⟨_, p₁, q₁⟩ := iha h₁'
          let ⟨_, p₂, q₂⟩ := ihb h₂'
          J (ParallelReduction.par p₁ p₂) (ParallelReduction.par q₁ q₂))
      h₁ h₂
