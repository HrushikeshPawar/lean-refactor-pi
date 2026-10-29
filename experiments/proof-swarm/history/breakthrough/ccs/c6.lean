theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  ⟨_, ChoiceBisim.choice h, fun _ _ hr μ => by
    cases hr <;> unfold lts at * <;> grind [ChoiceBisim, Bisimilarity.follow_fst, Bisimilarity.follow_snd, HomBisimilarity.refl]⟩
