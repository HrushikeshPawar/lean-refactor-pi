theorem bisimilarity_congr_choice :
    (p ~[lts (defs := defs)] q) → (choice p r) ~[lts (defs := defs)] (choice q r) := fun h =>
  ⟨_, ChoiceBisim.choice h, fun _ _ hr μ => by
    cases hr <;> simp only [lts] at * <;> constructor <;> intros <;> grind [ChoiceBisim, IsBisimulation, IsBisimulation.le_bisimilarity, HomBisimilarity.refl]⟩
