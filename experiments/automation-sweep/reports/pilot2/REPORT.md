# Automation sweep report

## Rows

| Row | Checked | Passed | Submitted tok | Best tok found | Best primary proxy (submitted) |
|---|---|---|---|---|---|
| Core.InitsUpdatesComm | 3491 | 0 | 64 | None | None (89.1) |
| Cslib.CCS.bisimilarity_congr_choice | 1817 | 0 | 68 | None | None (88.46) |
| Cslib.SKI.parallelReduction_diamond | 1663 | 28 | 133 | 93 | -263.56 (80.84) |

## Families

| Family | Tried | Compiled | Timed out | Beat parent | Best cut (tok) |
|---|---|---|---|---|---|
| golf-segment | 121 | 22 | 0 | 22 | 2 |
| golf-line | 1050 | 5 | 0 | 5 | 12 |
| golf-list | 97 | 1 | 0 | 1 | 2 |
| collapse | 836 | 0 | 12 | 0 | 0 |
| suggest | 1498 | 0 | 23 | 0 | 0 |
| closer | 1503 | 0 | 0 | 0 | 0 |
| hinted | 1500 | 0 | 14 | 0 | 0 |
| rewrite | 1 | 0 | 0 | 0 | 0 |
| from-grind? | 87 | 0 | 0 | 0 | 0 |
| from-simp_all? | 8 | 0 | 0 | 0 | 0 |
| from-simp? | 7 | 0 | 0 | 0 | 0 |
| from-rw? | 240 | 0 | 0 | 0 | 0 |
| from-exact? | 8 | 0 | 0 | 0 | 0 |
| from-try? | 11 | 0 | 0 | 0 | 0 |
| from-aesop? | 2 | 0 | 0 | 0 | 0 |
| from-grind | 2 | 0 | 0 | 0 | 0 |

## Timeouts by tactic (rerun these with a longer limit before judging them)

- `simp_all`: 12
- `cases`: 12
- `grind?`: 12
- `try?`: 11
- `grind`: 2

## Shortest compiled proof per row

### Cslib.SKI.parallelReduction_diamond — 93 tok via golf-line: `line case refl => exact ⟨y, g, .refl _⟩`

```lean
theorem parallelReduction_diamond : Diamond ParallelReduction := by
  intro a x y h g
  induction h generalizing y
  all_goals cases g
  case par.par a c b d ha hb ia ib e f he hf =>
    obtain ⟨u, hu, hv⟩ := ia he
    obtain ⟨v, hw, hz⟩ := ib hf
    exact ⟨_, hu.par hw, hv.par hz⟩
  all_goals unfold Join; aesop (add safe forward [I_irreducible, Ka_irreducible, Sab_irreducible]) (add safe [ParallelReduction.refl, ParallelReduction.red_I, ParallelReduction.red_K, ParallelReduction.red_S, ParallelReduction.par])
```

