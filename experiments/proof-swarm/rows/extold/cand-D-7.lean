open OldExpressions in
theorem extractedOldExprInVars :
  NormalizedOldExpr post →
  (extractOldExprVars post).Subset
  (Imperative.HasVarsPure.getVars post) := by
  rintro -
  apply List.Sublist.subset
  fun_induction Core.OldExpressions.extractOldExprVars
  any_goals apply List.nil_sublist
  assumption
  repeat' apply List.Sublist.append <;> try assumption
  apply List.Sublist.refl
  exact 0
