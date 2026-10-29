theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  case par => rcases g with _ | _ | _ | _ | ⟨e, f⟩ <;> sorry
  all_goals sorry
