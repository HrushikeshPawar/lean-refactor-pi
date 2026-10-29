open OldExpressions in
theorem substOldPostSubset:
  (Imperative.HasVarsPure.getVars (P:=Expression)
    (substOld h2 (Lambda.LExpr.fvar m h1 ty) post)).Subset
    (Imperative.HasVarsPure.getVars (P:=Expression) post ++ [h1]) := by
  dsimp [Imperative.HasVarsPure.getVars]
  intro
  fun_induction OldExpressions.substOld
  case' case1 | case2 | case3 | case4 | case8 => apply List.mem_append_left
  case' case7 => apply List.mem_append_right
  case' case5 => assumption
  all_goals simp only [Lambda.LExpr.LExpr.getVars,List.mem_append] at *; grind only
