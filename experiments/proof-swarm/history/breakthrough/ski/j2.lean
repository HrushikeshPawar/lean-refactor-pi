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
  case red_I.par | par.red_I | red_K.par | par.red_K | red_S.par | par.red_S =>
    first
      | obtain rfl := I_irreducible _ ‹_›
      | choose u hu h using Ka_irreducible _ _ ‹_›
        subst h
      | choose u v hu hv h using Sab_irreducible _ _ _ ‹_›
        subst h
    constructor
    constructor
    repeat' first | assumption | apply ParallelReduction.red_S | apply ParallelReduction.red_I | apply ParallelReduction.red_K | apply ParallelReduction.par
  all_goals
    constructor
    constructor
    all_goals constructor
    all_goals assumption
