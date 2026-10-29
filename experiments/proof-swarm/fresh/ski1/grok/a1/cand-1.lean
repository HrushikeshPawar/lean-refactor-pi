theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | refl =>
    exact ⟨c, hac, ParallelReduction.refl c⟩
  | red_I x =>
    cases hac with
    | refl =>
      exact ⟨x, ParallelReduction.refl x, ParallelReduction.red_I x⟩
    | red_I =>
      exact ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩
    | par hI hx =>
      have hxI : _ = SKI.I := I_irreducible _ hI
      subst hxI
      exact ⟨_, hx, ParallelReduction.red_I _⟩
  | red_K x y =>
    cases hac with
    | refl =>
      exact ⟨x, ParallelReduction.refl x, ParallelReduction.red_K x y⟩
    | red_K =>
      exact ⟨x, ParallelReduction.refl x, ParallelReduction.refl x⟩
    | par hKa hy =>
      obtain ⟨x', hx', rfl⟩ := Ka_irreducible x _ hKa
      exact ⟨x', hx', ParallelReduction.red_K x' _⟩
  | red_S x y z =>
    cases hac with
    | refl =>
      exact ⟨x ⬝ z ⬝ (y ⬝ z), ParallelReduction.refl _, ParallelReduction.red_S x y z⟩
    | red_S =>
      exact ⟨x ⬝ z ⬝ (y ⬝ z), ParallelReduction.refl _, ParallelReduction.refl _⟩
    | par hSab hz =>
      obtain ⟨x', y', hx', hy', rfl⟩ := Sab_irreducible x y _ hSab
      exact ⟨x' ⬝ _ ⬝ (y' ⬝ _),
        ParallelReduction.par (ParallelReduction.par hx' hz) (ParallelReduction.par hy' hz),
        ParallelReduction.red_S x' y' _⟩
  | par hx hy ihx ihy =>
    cases hac with
    | refl =>
      exact ⟨_, ParallelReduction.refl _, ParallelReduction.par hx hy⟩
    | red_I =>
      have hI := I_irreducible _ hx
      subst hI
      exact ⟨_, ParallelReduction.red_I _, hy⟩
    | red_K =>
      obtain ⟨u', hu, rfl⟩ := Ka_irreducible c _ hx
      exact ⟨u', ParallelReduction.red_K u' _, hu⟩
    | red_S u v w =>
      obtain ⟨u', v', hu, hv, rfl⟩ := Sab_irreducible u v _ hx
      exact ⟨u' ⬝ _ ⬝ (v' ⬝ _),
        ParallelReduction.red_S u' v' _,
        ParallelReduction.par (ParallelReduction.par hu hy) (ParallelReduction.par hv hy)⟩
    | par hx2 hy2 =>
      obtain ⟨zx, hzx, hzx2⟩ := ihx hx2
      obtain ⟨zy, hzy, hzy2⟩ := ihy hy2
      exact ⟨zx ⬝ zy, ParallelReduction.par hzx hzy, ParallelReduction.par hzx2 hzy2⟩
