theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  · use y, g, .refl _
  all_goals cases g
  case par.par ia ib e f he hf =>
    choose u hu hv using ia he
    choose v hw hz using ib hf
    constructor
    constructor
    any_goals apply ParallelReduction.par
    all_goals assumption
  all_goals
    first
      | obtain rfl := I_irreducible _ ‹_›
      | choose u hu h using Ka_irreducible _ _ ‹_›
        subst h
      | choose u v hu hv h using Sab_irreducible _ _ _ ‹_›
        subst h
      | skip
    constructor
    constructor
    try any_goals apply ParallelReduction.red_S
    try any_goals assumption
    all_goals try constructor
    all_goals try constructor
    all_goals try assumption
