theorem parallelReduction_diamond : Diamond ParallelReduction :=
  fun h₁ h₂ =>
    ParallelReduction.rec
      (motive := fun a b _ => ∀ {c}, ParallelReduction a c → Join ParallelReduction b c)
      (fun _ {c} h => ⟨c, h, ParallelReduction.refl c⟩)
      (fun x h =>
        h.casesOn (motive := fun s t _ => s = I ⬝ x → Join ParallelReduction x t)
          (fun _ e => match e with | rfl => ⟨x, ParallelReduction.refl x, ParallelReduction.red_I x⟩)
          (fun _ e => match (SKI.app.inj e).2 with | rfl => ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩)
          (fun _ _ e => nomatch (SKI.app.inj e).1)
          (fun _ _ _ e => nomatch (SKI.app.inj e).1)
          (fun _ i' _ x' ha hx e => match e with
            | rfl => match I_irreducible i' ha with
              | rfl => ⟨x', hx, ParallelReduction.red_I x'⟩)
          rfl)
      (fun x y h =>
        h.casesOn (motive := fun s t _ => s = K ⬝ x ⬝ y → Join ParallelReduction x t)
          (fun _ e => match e with | rfl => ⟨x, ParallelReduction.refl x, ParallelReduction.red_K x y⟩)
          (fun _ e => nomatch (SKI.app.inj e).1)
          (fun _ _ e => match e with | rfl => ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩)
          (fun _ _ _ e => nomatch (SKI.app.inj (SKI.app.inj e).1).1)
          (fun _ p' _ q' hp _ e => match e with
            | rfl =>
              let ⟨x', hx, e⟩ := Ka_irreducible x p' hp
              match e with
              | rfl => ⟨x', hx, ParallelReduction.red_K x' q'⟩)
          rfl)
      (fun x y z h =>
        h.casesOn (motive := fun s t _ => s = S ⬝ x ⬝ y ⬝ z → Join ParallelReduction (x ⬝ z ⬝ (y ⬝ z)) t)
          (fun _ e => match e with | rfl => ⟨_, ParallelReduction.refl _, ParallelReduction.red_S x y z⟩)
          (fun _ e => nomatch (SKI.app.inj e).1)
          (fun _ _ e => nomatch (SKI.app.inj (SKI.app.inj e).1).1)
          (fun _ _ _ e => match e with | rfl => ⟨_, ParallelReduction.refl _, ParallelReduction.refl _⟩)
          (fun _ p' _ q' hp hq e => match e with
            | rfl =>
              let ⟨x', y', hx, hy, e⟩ := Sab_irreducible x y p' hp
              match e with
              | rfl =>
                ⟨x' ⬝ q' ⬝ (y' ⬝ q'),
                  ParallelReduction.par (ParallelReduction.par hx hq) (ParallelReduction.par hy hq),
                  ParallelReduction.red_S x' y' q'⟩)
          rfl)
      (fun {a a'} {b b'} ha hb iha ihb h =>
        h.casesOn (motive := fun s t _ => s = a ⬝ b → Join ParallelReduction (a' ⬝ b') t)
          (fun _ e => match e with | rfl => ⟨a' ⬝ b', ParallelReduction.refl _, ParallelReduction.par ha hb⟩)
          (fun _ e => match e with
            | rfl => match I_irreducible a' ha with
              | rfl => ⟨b', ParallelReduction.red_I b', hb⟩)
          (fun u _ e => match e with
            | rfl =>
              let ⟨u', hu, e⟩ := Ka_irreducible u a' ha
              match e with
              | rfl => ⟨u', ParallelReduction.red_K u' b', hu⟩)
          (fun u v _ e => match e with
            | rfl =>
              let ⟨u', v', hu, hv, e⟩ := Sab_irreducible u v a' ha
              match e with
              | rfl =>
                ⟨u' ⬝ b' ⬝ (v' ⬝ b'), ParallelReduction.red_S u' v' b',
                  ParallelReduction.par (ParallelReduction.par hu hb) (ParallelReduction.par hv hb)⟩)
          (fun _ p' _ q' hp hq e => match e with
            | rfl =>
            let ⟨d₁, f₁, g₁⟩ := iha hp
            let ⟨d₂, f₂, g₂⟩ := ihb hq
            ⟨d₁ ⬝ d₂, ParallelReduction.par f₁ f₂, ParallelReduction.par g₁ g₂⟩)
          rfl)
      h₁ h₂
