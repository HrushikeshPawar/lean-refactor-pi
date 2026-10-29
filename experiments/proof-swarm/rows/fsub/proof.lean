lemma Typing.progress (der : Typing [] t τ) : t.Value ∨ ∃ t', t ⭢βᵛ t' := by
  generalize eq : nil = Γ at der
  let := der.wf.2.1
  induction der <;> subst_vars
  all_goals grind (gen := 2) => finish [→ canonical_form_abs, → canonical_form_tabs, → canonical_form_sum, → Red.abs, → Red.tabs, → Red.appₗ, → Red.appᵣ, → Red.tapp, → Red.let_bind, → Red.let_body, → Red.inl, → Red.inr, → Red.case, → Red.case_inl, → Red.case_inr]
