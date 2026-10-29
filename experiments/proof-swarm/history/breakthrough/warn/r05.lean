theorem putnam_1964_a4
(u : ℕ → ℤ)
(boundedu : ∃ B T : ℤ, ∀ n : ℕ, B ≤ u n ∧ u n ≤ T)
(hu : ∀ n ≥ 4, u n = ((u (n - 1) + u (n - 2) + u (n - 3) * u (n - 4)) : ℝ) / (u (n - 1) * u (n - 2) + u (n - 3) + u (n - 4)) ∧ (u (n - 1) * u (n - 2) + u (n - 3) + u (n - 4)) ≠ 0)
: (∃ N c : ℕ, c > 0 ∧ ∀ n ≥ N, u (n + c) = u n) := by
  choose B T hB using boundedu
  choose i j hij he using Set.finite_univ.exists_lt_map_eq_of_forall_mem fun n => Set.mem_univ fun k : Fin 4 => show Set.Icc B T from ⟨_,hB (n+k)⟩
  have heq m : u (i+m) = u (j+m) := by
    clear hij
    induction m using Nat.strong_induction_on
    rename_i m ih
    by_cases hm : m < 4
    · simpa using congrFun he ⟨m,hm⟩
    · rify
      rw [(hu _ (by omega)).1]
      symm
      rw [(hu _ (by omega)).1]
      simp (disch := omega) only [Nat.add_sub_assoc, ih]
  use i,j-i,Nat.sub_pos_of_lt hij
  intro n hn
  specialize heq (n-i)
  convert heq.symm using 2 <;> omega