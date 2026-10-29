theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c <;> cases hac
  case par.par =>
    rename_i _ _ _ _ _ _ ix iy _ _ h k
    obtain ⟨p, a1, a2⟩ := ix h
    obtain ⟨q, b1, b2⟩ := iy k
    exact ⟨p ⬝ q, .par a1 b1, .par a2 b2⟩
  all_goals (try (unfold Join; apply Exists.intro; constructor;
    all_goals (first | assumption | exact .red_I _ | exact .red_K .. | exact .red_S ..
      | exact .par ‹_› ‹_› | exact .refl _)))
  all_goals (try cases I_irreducible _ ‹_›)
  all_goals (try obtain ⟨w, hw, rfl⟩ := Ka_irreducible _ _ ‹_›)
  all_goals (try obtain ⟨u, v, hu, hv, rfl⟩ := Sab_irreducible _ _ _ ‹_›)
  all_goals (unfold Join; apply Exists.intro; constructor;
    all_goals (first | assumption | exact .red_I _ | exact .red_K .. | exact .red_S ..
      | exact .par ‹_› ‹_› | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .refl _))
