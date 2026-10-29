theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a b c hab hac
  induction hab generalizing c with
  | par hx hy ihx ihy =>
    cases hac with
    | par h1 h2 =>
      obtain ⟨p, a1, a2⟩ := ihx h1
      obtain ⟨q, b1, b2⟩ := ihy h2
      exact ⟨p ⬝ q, .par a1 b1, .par a2 b2⟩
    | refl | red_I | red_K | red_S => all_goals
      try cases I_irreducible _ ‹_›
      try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_›
      try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_›
      exact ⟨_,
        by first | exact ‹_› | exact .red_I _ | exact .red_K _ _ | exact .red_S _ _ _
          | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .par ‹_› ‹_› | exact .refl _,
        by first | exact ‹_› | exact .red_I _ | exact .red_K _ _ | exact .red_S _ _ _
          | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .par ‹_› ‹_› | exact .refl _⟩
  | refl | red_I | red_K | red_S =>
    cases hac <;>
      try cases I_irreducible _ ‹_› <;>
      try obtain ⟨_, _, rfl⟩ := Ka_irreducible _ _ ‹_› <;>
      try obtain ⟨_, _, _, _, rfl⟩ := Sab_irreducible _ _ _ ‹_› <;>
      exact ⟨_,
        by first | exact ‹_› | exact .red_I _ | exact .red_K _ _ | exact .red_S _ _ _
          | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .par ‹_› ‹_› | exact .refl _,
        by first | exact ‹_› | exact .red_I _ | exact .red_K _ _ | exact .red_S _ _ _
          | exact .par (.par ‹_› ‹_›) (.par ‹_› ‹_›) | exact .par ‹_› ‹_› | exact .refl _⟩
