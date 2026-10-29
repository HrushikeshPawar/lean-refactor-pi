theorem InitsUpdatesComm
  {P : PureExpr} {σ σ' σ'' : SemanticStore P}
  {ks ks' : List P.Ident} {vs vs' : List P.Expr} :
  UpdateStates σ ks vs σ' →
  InitStates σ' ks' vs' σ'' →
  ∃ σ₁,
    σ₁ = (updatedStates σ ks' vs') ∧
    InitStates σ ks' vs' σ₁ ∧
    UpdateStates σ₁ ks vs σ'' := by
  intro hu hi
  let := InitStatesLength hi
  apply exists_eq_left.2
  constructor
  apply updatedStatesInit
  assumption
  apply UpdateStatesNotDefMonotone'
  exact InitStatesNotDefined hi
  assumption
  exact InitStatesNodup hi
  cases InitStatesUpdated hi
  cases UpdateStatesUpdated hu
  let := UpdateStatesLength hu
  refine Eq.subst ?_ $ updatedStatesUpdate this $ updatedStatesDefMonotone $ UpdateStatesDefined' hu
  apply updatedStatesComm
  grind [List.map_fst_zip, List.unzip_fst, List.Disjoint, isDefined, isNotDefined, InitStatesNotDefined hi, UpdateStatesDefined hu]