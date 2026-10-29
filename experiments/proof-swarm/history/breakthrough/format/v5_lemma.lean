private lemma hh (S : Type*) [Fintype S] [Nonempty S] (P : Finset (Set S))
 (hPP : ∀ T ∈ P, ∀ U ∈ P, T ∩ U ≠ ∅)
 (hPS : ¬∃ T : Set S, T ∉ P ∧ (∀ U ∈ P, T ∩ U ≠ ∅)) : (P.card = 2 ^ (Fintype.card S - 1)) := by
  simp_all only [← Set.disjoint_iff_inter_eq_empty.not]
  apply Nat.mul_right_cancel Nat.two_pos
  rw [Nat.pow_pred_mul Fintype.card_pos, mul_comm, ← Fintype.card_set]
  apply (Set.Intersecting.is_max_iff_card_eq hPP).mp
  clear hPP
  grind [Set.Intersecting]

theorem putnam_1964_b2
(S : Type*) [Fintype S] [Nonempty S]
(P : Finset (Set S))
(hPP : ∀ T ∈ P, ∀ U ∈ P, T ∩ U ≠ ∅)
(hPS : ¬∃ T : Set S, T ∉ P ∧ (∀ U ∈ P, T ∩ U ≠ ∅))
: (P.card = 2 ^ (Fintype.card S - 1)) := hh S P hPP hPS
