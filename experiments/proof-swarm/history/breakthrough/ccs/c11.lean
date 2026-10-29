theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  HomBisimilarity.symm_simulation ▸ ⟨_, ChoiceBisim.choice h, ⟨by
    intros
    cases_type ChoiceBisim
    all_goals
      constructor
      symm
      assumption⟩, by
    rintro _ _ (h | h) _ _ t
    · cases t
      · exact (h.follow_fst ‹_›).imp fun _ => And.imp Tr.choiceL .bisim
      · exact ⟨_, .choiceR ‹_›, .bisim (HomBisimilarity.refl _)⟩
    · exact (h.follow_fst t).imp fun _ => And.imp_right .bisim⟩
