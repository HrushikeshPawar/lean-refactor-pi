theorem putnam_1995_a3
(relation : (Fin 9 → ℤ) → (Fin 9 → ℤ) → Prop)
(digits_to_num : (Fin 9 → ℤ) → ℤ)
(hdigits_to_num : digits_to_num = fun dig => ∑ i : Fin 9, (dig i) * 10^i.1)
(hrelation : ∀ d e : (Fin 9 → ℤ), relation d e ↔ (∀ i : Fin 9, d i < 10 ∧ d i ≥ 0 ∧ e i < 10 ∧ e i ≥ 0) ∧ (∀ i : Fin 9, 7 ∣ (digits_to_num (fun j : Fin 9 => if j = i then e j else d j))))
: ∀ d e f : (Fin 9 → ℤ), ((relation d e) ∧ (relation e f)) → (∀ i : Fin 9, 7 ∣ d i - f i) := by
  subst digits_to_num
  let W (a : Fin 9 → ℤ) := fun i => a i * 10 ^ i.val
  have H {a b : Fin 9 → ℤ} (h : relation a b) (i : Fin 9) :
      7 ∣ (∑ j, W a j) + (W b i - W a i) := by
    rw [← Fintype.sum_ite_eq' i (fun j => W b j - W a j), ← Finset.sum_add_distrib]
    simp only [W, add_ite, add_sub_cancel, add_zero, ← ite_mul]
    exact ((hrelation a b).mp h).2 i
  intro d e f h i
  have hs := Finset.dvd_sum (s := Finset.univ) (fun j _ => H h.1 j)
  simp only [Finset.sum_add_distrib, Finset.sum_sub_distrib, Fin.sum_const] at hs
  apply ((show IsCoprime (7 : ℤ) 10 from by decide).pow_right (n := i.val)).dvd_of_dvd_mul_right
  apply (Int.dvd_add_mul_self (c := ∑ j, W d j)).mp
  refine Eq.substr (p := (7 ∣ ·)) ?_ (dvd_sub hs (dvd_add (H h.1 i) (H h.2 i)))
  ring