theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  HomBisimilarity.symm_simulation ▸ ⟨_, ChoiceBisim.choice h, ⟨by
    intros
    cases_type ChoiceBisim
    all_goals
      constructor
      symm
      assumption⟩, by
    intro
    intros
    cases_type ChoiceBisim
    all_goals expose_names
    · cases h_2
      all_goals expose_names
      · exact (h_1.follow_fst h_2).imp fun y => And.imp Tr.choiceL .bisim
      · use s₁', Tr.choiceR h_2
        right
        apply_rfl
    · exact (h_2.follow_fst h_1).imp fun y => And.imp_right .bisim⟩
