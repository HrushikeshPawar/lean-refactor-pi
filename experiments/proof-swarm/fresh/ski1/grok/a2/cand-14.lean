theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c h1 h2
  induction h1 generalizing c <;> cases h2
  all_goals try cases I_irreducible _ (by assumption)
  all_goals try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ (by assumption)
  all_goals try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ (by assumption)
  all_goals try have ⟨_, _, _⟩ := ‹∀ {c : SKI}, _ ⭢ₚ c → Join ParallelReduction _ c› (by assumption)
  all_goals try have ⟨_, _, _⟩ := ‹∀ {c : SKI}, _ ⭢ₚ c → Join ParallelReduction _ c› (by assumption)
  all_goals repeat (first
    | assumption
    | exact .refl _
    | exact .red_I _
    | exact .red_K ..
    | exact .red_S ..
    | apply ParallelReduction.par
    | apply Exists.intro
    | apply And.intro)
