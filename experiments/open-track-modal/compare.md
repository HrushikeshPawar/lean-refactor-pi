# Compile comparison

Theorem Cslib.SKI.parallelReduction_diamond; fast check, score = estimated proxy (assumes full compat). Cell = n drafts / n compiling / best score (tokens, heartbeats).

| turn | deepseek | 20261024-151550-qwen38 | 20261024-155626-qwen38-mtp-kv8-wlow | 20261024-161529-gemma31-mtp | 20261024-171052-leanstral-tp2 |
|---|---|---|---|---|---|
| v9-plan-ski-01-c0-p3 | 2/0 | - | - | 1/0 | - |
| v9-plan-ski-01-c4-p4 | - | - | - | 1/0 | - |
| v9-plan-ski-01-c3-p4 | - | - | 2/0 | - | - |
| v9-plan-ski-01-c2-p10 | - | - | - | 1/1/53.6 (357t, 712hb) | 6/0 |
| v9-plan-ski-01-c4-p12 | - | 2/0 | - | 1/1/50.2 (385t, 758hb) | - |
| v9-plan-ski-01-c0-p9 | 1/0 | - | - | 1/1/61.99 (339t, 425hb) | - |
| v9-plan-ski-01-c1-p14 | 3/0 | - | - | 2/0 | 4/0 |
| v9-plan-ski-01-c3-p13 | 3/2/64.71 (324t, 363hb) | 1/0 | - | 1/0 | - |
| v9-plan-ski-01-c2-p16 | 2/1/65.29 (314t, 373hb) | 2/0 | 2/0 | 1/0 | - +1 unscored op |
| v9-plan-ski-01-c1-p24 | - | 2/1/59.82 (344t, 498hb) | 1/1/56.79 (381t, 498hb) | - | - |
| v9-plan-ski-01-c4-p20 | - | - | - | - | 2/1/65.16 (313t, 382hb) |
| v9-plan-ski-01-c0-p15 | - | - | - | - | 1/0 |
| v9-plan-ski-01-c3-p22 | - | - | 1/0 | 2/0 | 3/3/65.61 (309t, 377hb) |
| v9-plan-ski-01-c1-p34 | - | - | - | - | 2/0 |
| v9-plan-ski-01-c4-p28 | 3/2/65.67 (305t, 388hb) | - | 4/1/65.61 (309t, 377hb) | 1/0 | - |
| v9-plan-ski-01-c3-p31 | 2/2/65.93 (303t, 384hb) | 3/3/65.97 (301t, 389hb) | - | - | 2/1/65.97 (301t, 389hb) |
| v9-plan-ski-01-c2-p23 | - | - | 2/1/64.51 (320t, 385hb) | - | - |
| v9-plan-ski-01-c1-p44 | 2/2/66.81 (292t, 385hb) | 2/1/66.37 (297t, 386hb) | 1/1/66.81 (292t, 385hb) | 1/0 | 1/0 |

## Totals

| source | drafts | compiling | rate | vs deepseek best (beat/tie/lose) | tool-name agreement (20 turns) | mean lean s/draft |
|---|---|---|---|---|---|---|
| deepseek | 18 | 9 | 50% | 0/8/0 | 20/20 | 7.5 |
| 20261024-151550-qwen38 | 12 | 5 | 42% | 1/3/4 | 11/20 | 6.0 |
| 20261024-155626-qwen38-mtp-kv8-wlow | 13 | 4 | 31% | 0/4/4 | 8/20 | 7.4 |
| 20261024-161529-gemma31-mtp | 13 | 3 | 23% | 1/2/5 | 7/20 | 7.9 |
| 20261024-171052-leanstral-tp2 | 21 | 5 | 24% | 1/3/4 | 10/20 | 2.8 |

## First error of non-compiling drafts

- v9-plan-ski-01-c0-p3 [deepseek d1]: too many variable names provided
- v9-plan-ski-01-c0-p3 [deepseek d2]: unsolved goals
- v9-plan-ski-01-c0-p3 [20261024-161529-gemma31-mtp d1]: redundant parameter `parallelReduction_diamond`, `grind` uses local hypotheses automatically
- v9-plan-ski-01-c4-p4 [20261024-161529-gemma31-mtp d1]: unexpected identifier; expected ')'
- v9-plan-ski-01-c3-p4 [20261024-155626-qwen38-mtp-kv8-wlow d1]: `grind` failed
- v9-plan-ski-01-c3-p4 [20261024-155626-qwen38-mtp-kv8-wlow d2]: `grind` failed
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d1]: Application type mismatch: The argument
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d2]: Forbidden construct: sorry.
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d3]: unsolved goals
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d4]: unsolved goals
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d5]: unsolved goals
- v9-plan-ski-01-c2-p10 [20261024-171052-leanstral-tp2 d6]: Forbidden construct: macro/elab/notation.
- v9-plan-ski-01-c4-p12 [20261024-151550-qwen38 d1]: fail to show termination for
- v9-plan-ski-01-c4-p12 [20261024-151550-qwen38 d2]: Application type mismatch: The argument
- v9-plan-ski-01-c0-p9 [deepseek d1]: don't know how to synthesize placeholder
- v9-plan-ski-01-c1-p14 [deepseek d1]: `grind` failed
- v9-plan-ski-01-c1-p14 [deepseek d2]: Tactic `aesop` failed, made no progress
- v9-plan-ski-01-c1-p14 [deepseek d3]: `grind` failed
- v9-plan-ski-01-c1-p14 [20261024-161529-gemma31-mtp d1]: unsolved goals
- v9-plan-ski-01-c1-p14 [20261024-161529-gemma31-mtp d2]: unsolved goals
- v9-plan-ski-01-c1-p14 [20261024-171052-leanstral-tp2 d1]: Invalid rewrite argument: The pattern to be substituted is a metavariable (`?m.1101`) in this equality
- v9-plan-ski-01-c1-p14 [20261024-171052-leanstral-tp2 d2]: Forbidden construct: sorry.
- v9-plan-ski-01-c1-p14 [20261024-171052-leanstral-tp2 d3]: unsolved goals
- v9-plan-ski-01-c1-p14 [20261024-171052-leanstral-tp2 d4]: Application type mismatch: The argument
- v9-plan-ski-01-c3-p13 [deepseek d3]: Tactic `rcases` failed: `x✝ : ?m.398` is not an inductive datatype
- v9-plan-ski-01-c3-p13 [20261024-151550-qwen38 d1]: (lean.unknownIdentifier): Unknown identifier `a₂`
- v9-plan-ski-01-c3-p13 [20261024-161529-gemma31-mtp d1]: Unnecessary `generalizing` argument: Variable `h₂` is generalized automatically
- v9-plan-ski-01-c2-p16 [deepseek d1]: unsolved goals
- v9-plan-ski-01-c2-p16 [20261024-151550-qwen38 d1]: Alternative `red_K` has not been provided
- v9-plan-ski-01-c2-p16 [20261024-151550-qwen38 d2]: unexpected token '|'; expected rcasesPat
- v9-plan-ski-01-c2-p16 [20261024-155626-qwen38-mtp-kv8-wlow d1]: Tactic `subst` failed: invalid equality proof, it is not of the form (x = t) or (t = x)
- v9-plan-ski-01-c2-p16 [20261024-155626-qwen38-mtp-kv8-wlow d2]: Alternative `red_K` has not been provided
- v9-plan-ski-01-c2-p16 [20261024-161529-gemma31-mtp d1]: Application type mismatch: The argument
- v9-plan-ski-01-c1-p24 [20261024-151550-qwen38 d2]: Alternative `red_K` has not been provided
- v9-plan-ski-01-c4-p20 [20261024-171052-leanstral-tp2 d2]: unsolved goals
- v9-plan-ski-01-c0-p15 [20261024-171052-leanstral-tp2 d1]: (lean.unknownIdentifier): Unknown identifier `hw`
- v9-plan-ski-01-c3-p22 [20261024-155626-qwen38-mtp-kv8-wlow d1]: Type mismatch
- v9-plan-ski-01-c3-p22 [20261024-161529-gemma31-mtp d1]: unsolved goals
- v9-plan-ski-01-c3-p22 [20261024-161529-gemma31-mtp d2]: unsolved goals
- v9-plan-ski-01-c1-p34 [20261024-171052-leanstral-tp2 d1]: Forbidden construct: sorry.
- v9-plan-ski-01-c1-p34 [20261024-171052-leanstral-tp2 d2]: unsolved goals
- v9-plan-ski-01-c4-p28 [deepseek d3]: typeclass instance problem is stuck
- v9-plan-ski-01-c4-p28 [20261024-155626-qwen38-mtp-kv8-wlow d2]: typeclass instance problem is stuck
- v9-plan-ski-01-c4-p28 [20261024-155626-qwen38-mtp-kv8-wlow d3]: typeclass instance problem is stuck
- v9-plan-ski-01-c4-p28 [20261024-155626-qwen38-mtp-kv8-wlow d4]: Application type mismatch: The argument
- v9-plan-ski-01-c4-p28 [20261024-161529-gemma31-mtp d1]: unsolved goals
- v9-plan-ski-01-c3-p31 [20261024-171052-leanstral-tp2 d2]: don't know how to synthesize placeholder
- v9-plan-ski-01-c2-p23 [20261024-155626-qwen38-mtp-kv8-wlow d2]: Tactic `contradiction` failed
- v9-plan-ski-01-c1-p44 [20261024-151550-qwen38 d2]: don't know how to synthesize placeholder
- v9-plan-ski-01-c1-p44 [20261024-161529-gemma31-mtp d1]: don't know how to synthesize placeholder
- v9-plan-ski-01-c1-p44 [20261024-171052-leanstral-tp2 d1]: Application type mismatch: The argument
