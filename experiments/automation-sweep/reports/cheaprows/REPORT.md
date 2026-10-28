# Automation sweep report

## Rows

| Row | Checked | Passed | Submitted tok | Best tok found | Best primary proxy (submitted) |
|---|---|---|---|---|---|
| Cslib.LambdaCalculus.LocallyNameless.Fsub.Typing.p | 2001 | 51 | 71 | 64 | 89.61 (91.45) |
| putnam_1964_a4 | 281 | 1 | 147 | 132 | 91.13 (96.39) |
| putnam_1964_b2 | 0 | 0 | 32 | None | None (99.11) |

## Families

| Family | Tried | Compiled | Timed out | Beat parent | Best cut (tok) |
|---|---|---|---|---|---|
| golf-segment | 142 | 51 | 0 | 51 | 3 |
| rewrite | 2 | 1 | 0 | 1 | 4 |
| closer | 203 | 0 | 0 | 0 | 0 |
| mathlib | 173 | 0 | 0 | 0 | 0 |
| closer-all | 202 | 0 | 0 | 0 | 0 |
| mathlib-all | 173 | 0 | 0 | 0 | 0 |
| hinted | 202 | 0 | 8 | 0 | 0 |
| hinted-all | 201 | 0 | 6 | 0 | 0 |
| golf-line | 201 | 0 | 0 | 0 | 0 |
| suggest | 202 | 0 | 2 | 0 | 0 |
| golf-list | 200 | 0 | 0 | 0 | 0 |
| collapse | 159 | 0 | 3 | 0 | 0 |
| from-rw? | 184 | 0 | 0 | 0 | 0 |
| from-aesop? | 23 | 0 | 0 | 0 | 0 |
| from-simp_all? | 12 | 0 | 0 | 0 | 0 |
| from-simp? | 3 | 0 | 0 | 0 | 0 |

## Timeouts by tactic (rerun these with a longer limit before judging them)

- `simp_all`: 6
- `all_goals`: 6
- `obtain`: 2
- `simp`: 2
- `hint`: 1
- `rw?`: 1
- `induction`: 1

## Shortest compiled proof per row

### Cslib.LambdaCalculus.LocallyNameless.Fsub.Typing.progress — 64 tok via golf-segment: `segment subst_vars`

```lean
lemma Typing.progress (der : Typing [] t τ) : t.Value ∨ ∃ t', t ⭢βᵛ t' := by
  generalize eq : nil = Γ at der
  have := der.wf.2.1
  induction der
  all_goals grind (gen := 2) [→ canonical_form_abs, → canonical_form_tabs, canonical_form_sum, → Red.abs, → Red.tabs, → Red.appₗ, → Red.appᵣ, → Red.tapp, → Red.let_bind, Red.let_body, → Red.inl, → Red.inr, → Red.case, → Red.case_inl, Red.case_inr]
```

### putnam_1964_a4 — 132 tok via rewrite: `simp_all-unonly`

```lean
theorem putnam_1964_a4
(u : ℕ → ℤ)
(boundedu : ∃ B T : ℤ, ∀ n : ℕ, B ≤ u n ∧ u n ≤ T)
(hu : ∀ n ≥ 4, u n = ((u (n - 1) + u (n - 2) + u (n - 3) * u (n - 4)) : ℝ) / (u (n - 1) * u (n - 2) + u (n - 3) + u (n - 4)) ∧ (u (n - 1) * u (n - 2) + u (n - 3) + u (n - 4)) ≠ 0)
: (∃ N c : ℕ, c > 0 ∧ ∀ n ≥ N, u (n + c) = u n) := by
  choose B T hB using boundedu
  choose i j hij he using Set.finite_univ.exists_lt_map_eq_of_forall_mem fun n => Set.mem_univ fun k : Fin 4 => show Set.Icc B T from ⟨_,hB (n+k)⟩
  refine ⟨i,j-i,Nat.sub_pos_of_lt hij,?_⟩
  intro n
  induction n using Nat.strong_induction_on
  rename_i n ih
  intro hn
  by_cases hm : n < i+4
  · convert (congrArg Subtype.val (congrFun he ⟨n-i,by omega⟩)).symm using 2 <;> simp_all <;> omega
  · rify
    rw [(hu n (by omega)).1, (hu _ (by omega)).1]
    simp (disch := omega) only [Nat.sub_add_comm, ih]
```

