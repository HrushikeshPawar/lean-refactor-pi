theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun h₁ h₂ =>
    let J {u v w} (p : ParallelReduction u w) (q : ParallelReduction v w) :
        Join ParallelReduction u v := ⟨w, p, q⟩
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun _ {c} h => J h (ParallelReduction.refl c))
      (fun x {c} h => match h with
        | .refl _ => J (ParallelReduction.refl x) (ParallelReduction.red_I x)
        | .red_I _ => J (ParallelReduction.refl x) (ParallelReduction.refl x)
        | .par hI hx => J hx (Eq.symm (I_irreducible _ hI) ▸ ParallelReduction.red_I _))
      (fun x y {c} h => match h with
        | .refl _ => J (ParallelReduction.refl x) (ParallelReduction.red_K x y)
        | .red_K _ _ => J (ParallelReduction.refl x) (ParallelReduction.refl x)
        | .par hK _ =>
          let ⟨x', hx, e⟩ := Ka_irreducible x _ hK
          J hx (e.symm ▸ ParallelReduction.red_K x' _))
      (fun x y z {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.red_S x y z)
        | .red_S _ _ _ => J (ParallelReduction.refl _) (ParallelReduction.refl _)
        | .par hS hz =>
          let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y _ hS
          J (ParallelReduction.par (ParallelReduction.par hx hz) (ParallelReduction.par hy hz))
            (e.symm ▸ ParallelReduction.red_S x' y' _))
      (fun {a a'} {b b'} ha hb iha ihb {c} h => match h with
        | .refl _ => J (ParallelReduction.refl _) (ParallelReduction.par ha hb)
        | .red_I _ => J (Eq.symm (I_irreducible a' ha) ▸ ParallelReduction.red_I b') hb
        | .red_K x _ =>
          let ⟨x', hx, e⟩ := Ka_irreducible x a' ha
          J (e.symm ▸ ParallelReduction.red_K x' b') hx
        | .red_S x y _ =>
          let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y a' ha
          J (e.symm ▸ ParallelReduction.red_S x' y' b')
            (ParallelReduction.par (ParallelReduction.par hx hb) (ParallelReduction.par hy hb))
        | .par h₁' h₂' =>
          let ⟨_, p₁, q₁⟩ := iha h₁'
          let ⟨_, p₂, q₂⟩ := ihb h₂'
          J (ParallelReduction.par p₁ p₂) (ParallelReduction.par q₁ q₂))
      h₁ h₂
