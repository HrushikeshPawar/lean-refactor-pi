theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro x y z h1
  induction h1 generalizing z with
  | refl => intro _ h2; exact ⟨_, h2, .refl _⟩
  | red_I a =>
    intro h2; cases h2 <;> try exact ⟨_, .refl _, by constructor <;> try assumption⟩
    obtain rfl := I_irreducible _ ‹I ⭢ₚ _›
    exact ⟨_, ‹a ⭢ₚ _›, .red_I _⟩
  | red_K a b =>
    intro h2; cases h2 <;> try exact ⟨_, .refl _, by constructor <;> try assumption⟩
    obtain ⟨a', ha, rfl⟩ := Ka_irreducible _ _ ‹(K ⬝ _) ⭢ₚ _›
    exact ⟨a', ha, .red_K _ _⟩
  | red_S a b c =>
    intro h2; cases h2 <;> try exact ⟨_, .refl _, by constructor <;> try assumption⟩
    obtain ⟨a', b', ha, hb, rfl⟩ := Sab_irreducible _ _ _ ‹(S ⬝ _ ⬝ _) ⭢ₚ _›
    exact ⟨_, (ha.par ‹c ⭢ₚ _›).par (hb.par ‹c ⭢ₚ _›), .red_S _ _ _⟩
  | par ha hb iha ihb =>
    intro h2; cases h2 <;> try exact ⟨_, .refl _, by constructor <;> try assumption⟩
    · obtain rfl := I_irreducible _ ha; exact ⟨_, .red_I _, hb⟩
    · obtain ⟨a', ha', rfl⟩ := Ka_irreducible _ _ ha; exact ⟨a', .red_K _ _, ha'⟩
    · obtain ⟨a', b', ha', hb', rfl⟩ := Sab_irreducible _ _ _ ha; exact ⟨_, .red_S _ _ _, (ha'.par hb).par (hb'.par hb)⟩
    · obtain ⟨d1, hd1, hd1'⟩ := iha ‹_ ⭢ₚ _›; obtain ⟨d2, hd2, hd2'⟩ := ihb ‹_ ⭢ₚ _›; exact ⟨d1 ⬝ d2, hd1.par hd2, hd1'.par hd2'⟩
