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
    · cases_type LTS.Tr <;> expose_names
      · exact (h_1.follow_fst h_2).imp fun _ => And.imp Tr.choiceL ChoiceBisim.bisim
      · use s₁', Tr.choiceR h_2
        right
        apply_rfl
    · expose_names
      exact (h_2.follow_fst h_1).imp fun _ => And.imp_right ChoiceBisim.bisim⟩
