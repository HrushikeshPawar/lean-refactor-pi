# swarm4 ledger: time | lane | cand | idea | tokens | hb | proxy | result (rejections included)
19:57:19 | D | cand-D-1.lean | dotdot-elide fiberwiseDistance and is_fiber args | 157 | None | None | FAIL: unexpected '..'
20:02:56 | D | cand-D-2.lean | drop open Nat/Finset/Code prefixes; rw not conv | 165 | None | None | FAIL: Application type mismatch: The argument LT.lt.le (fin_ℓ_steps_lt_ℓ_add_R i steps h_i_add_steps) has type ↑i + steps ≤ ℓ + ?m.209 of sort `Prop` but is expected to have type ?m.206 of sort `Type ?u.96`
20:04:31 | D | cand-D-3.lean | drop non-protected Nat/Finset/Code prefixes; rw not conv | 165 | None | None | FAIL: ambiguous term, use fully qualified name, possible interpretations [@_root_.mul_le_mul_left, @Nat.mul_le_mul_left]
20:05:12 | D | cand-D-4.lean | qualify only ambiguous mul_le_mul_left; drop other prefixes; rw | 165 | 2664 | 90.56 | PASS
20:25:05 | D | cand-D-5.lean | rw not conv; name distFromCode args f and ↑g | 166 | 2482 | 90.93 | PASS
20:25:50 | D | cand-D-6.lean | name distFromCode args f and ↑g | 168 | 2344 | 91.18 | PASS
20:29:15 | D | cand-D-8.lean | drop classical; DecidableEq already in scope | 166 | None | None | FAIL: failed to synthesize Fintype ↑(fiberwiseDisagreementSet 𝔽q β i steps h_i_add_steps f ↑g) Hint: Additional diagnostic information may be available using the `set_option diagnostics true` command.
20:30:20 | D | cand-D-9.lean | name Fintype.ofFinite on disagreement set before toFinset | 180 | 2460 | 90.66 | PASS
