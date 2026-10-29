theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  HomBisimilarity.symm_simulation ▸ ⟨_, ChoiceBisim.choice h, ⟨fun _ _ => ChoiceBisim.rec (.choice ·.symm) (.bisim ·.symm)⟩, fun
    | _, _, .bisim h', _, _, t => (h'.follow_fst t).imp fun _ => And.imp_right .bisim
    | _, _, .choice h', _, _, .choiceL t => (h'.follow_fst t).imp fun _ => And.imp Tr.choiceL .bisim
    | _, _, .choice _, _, _, .choiceR t => ⟨_, .choiceR t, .bisim (HomBisimilarity.refl _)⟩⟩
