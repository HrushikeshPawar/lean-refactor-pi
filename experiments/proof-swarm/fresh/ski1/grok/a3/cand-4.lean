theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun h₁ h₂ =>
    let M (b s0 s t : SKI) (_ : ParallelReduction s t) : Prop :=
      s = s0 → Join ParallelReduction b t
    let J {u v w} (p : ParallelReduction u w) (q : ParallelReduction v w) : Join ParallelReduction u v :=
      ⟨w, p, q⟩
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun _ {c} h => J h (ParallelReduction.refl c))
      (fun x {c} h =>
        h.casesOn (motive := M x (I ⬝ x))
          (fun _ e => J (ParallelReduction.refl x) (Eq.symm e ▸ ParallelReduction.red_I x))
          (fun _ e => match (SKI.app.inj e).2 with | rfl => J (ParallelReduction.refl _) (ParallelReduction.refl _))
          (fun _ _ e => SKI.noConfusion (SKI.app.inj e).1)
          (fun _ _ _ e => SKI.noConfusion (SKI.app.inj e).1)
          (fun _ i' _ x' ha hx e =>
            let ⟨ea, eb⟩ := SKI.app.inj e
            J (eb ▸ hx) (Eq.symm (I_irreducible i' (ea ▸ ha)) ▸ ParallelReduction.red_I x'))
          rfl)
      (fun x y {c} h =>
        h.casesOn (motive := M x (K ⬝ x ⬝ y))
          (fun _ e => J (ParallelReduction.refl x) (Eq.symm e ▸ ParallelReduction.red_K x y))
          (fun _ e => SKI.noConfusion (SKI.app.inj e).1)
          (fun _ _ e => match (SKI.app.inj (SKI.app.inj e).1).2 with | rfl => J (ParallelReduction.refl _) (ParallelReduction.refl _))
          (fun _ _ _ e => SKI.noConfusion (SKI.app.inj (SKI.app.inj e).1).1)
          (fun _ p' _ q' hp _ e =>
            let ⟨ea, _⟩ := SKI.app.inj e
            let ⟨x', hx, ek⟩ := Ka_irreducible x p' (ea ▸ hp)
            J hx (Eq.symm ek ▸ ParallelReduction.red_K x' q'))
          rfl)
      (fun x y z {c} h =>
        h.casesOn (motive := M (x ⬝ z ⬝ (y ⬝ z)) (S ⬝ x ⬝ y ⬝ z))
          (fun _ e => J (ParallelReduction.refl _) (Eq.symm e ▸ ParallelReduction.red_S x y z))
          (fun _ e => SKI.noConfusion (SKI.app.inj e).1)
          (fun _ _ e => SKI.noConfusion (SKI.app.inj (SKI.app.inj e).1).1)
          (fun _ _ _ e => match e with | rfl => J (ParallelReduction.refl _) (ParallelReduction.refl _))
          (fun _ p' _ q' hp hq e =>
            let ⟨ea, eb⟩ := SKI.app.inj e
            let ⟨x', y', hx, hy, es⟩ := Sab_irreducible x y p' (ea ▸ hp)
            J (ParallelReduction.par (ParallelReduction.par hx (eb ▸ hq)) (ParallelReduction.par hy (eb ▸ hq)))
              (Eq.symm es ▸ ParallelReduction.red_S x' y' q'))
          rfl)
      (fun {a a'} {b b'} ha hb iha ihb {c} h =>
        h.casesOn (motive := M (a' ⬝ b') (a ⬝ b))
          (fun _ e => J (ParallelReduction.refl _) (Eq.symm e ▸ ParallelReduction.par ha hb))
          (fun _ e =>
            let ⟨ea, eb⟩ := SKI.app.inj e
            J (Eq.symm (I_irreducible a' (Eq.symm ea ▸ ha)) ▸ ParallelReduction.red_I b')
              (Eq.symm eb ▸ hb))
          (fun u _ e =>
            let ⟨ea, _⟩ := SKI.app.inj e
            let ⟨u', hu, ek⟩ := Ka_irreducible u a' (Eq.symm ea ▸ ha)
            J (Eq.symm ek ▸ ParallelReduction.red_K u' b') hu)
          (fun u v _ e =>
            let ⟨ea, eb⟩ := SKI.app.inj e
            let ⟨u', v', hu, hv, es⟩ := Sab_irreducible u v a' (Eq.symm ea ▸ ha)
            J (Eq.symm es ▸ ParallelReduction.red_S u' v' b')
              (ParallelReduction.par (ParallelReduction.par hu (Eq.symm eb ▸ hb))
                (ParallelReduction.par hv (Eq.symm eb ▸ hb))))
          (fun _ p' _ q' hp hq e =>
            let ⟨ep, eq⟩ := SKI.app.inj e
            let ⟨d₁, f₁, g₁⟩ := iha (ep ▸ hp)
            let ⟨d₂, f₂, g₂⟩ := ihb (eq ▸ hq)
            J (ParallelReduction.par f₁ f₂) (ParallelReduction.par g₁ g₂))
          rfl)
      h₁ h₂
