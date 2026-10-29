theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  ⟨_, ChoiceBisim.choice h, fun _ _ hr μ => by
    cases hr
    · constructor <;> intro _ t <;> cases t <;> grind [Bisimilarity.follow_fst, Bisimilarity.follow_snd, ChoiceBisim, Tr.choiceL, Tr.choiceR, HomBisimilarity.refl]
    · grind [Bisimilarity.follow_fst, Bisimilarity.follow_snd, ChoiceBisim]⟩
