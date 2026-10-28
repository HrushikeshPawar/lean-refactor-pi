**Question.** How much of our result comes from the hand-built harness, compared with stock Codex CLI used out of the box on the same theorem (`Cslib.SKI.parallelReduction_diamond`)?

**Setup.** Stock Codex CLI 0.163 with gpt-6.1-sol as the main agent, gpt-6-luna subagents, lean-lsp-mcp 0.31.0, and a read-only `score` command, run in a bwrap sandbox from scratch (launch steps in LAUNCH.md). The score tool calls the repo's `arena` engine through `oob_score.py`, so this needs the harness at tag v9. Fair baseline: the v9 harness with Sol and DeepSeek workers, $2.5 budget.

**Result.** oob-sol-ski-01 (neutral prompt): 73.46 at $1.08, quit on its own at 14 minutes. oob-sol-ski-1b (delegation, 3 resumes): 72.51 at $2.52. oob-sol-ski-1c (1b plus our packet minus its Team section): 76.82 at $1.71, cut short by the Codex usage limit. oob-sol-wick-seed-01 reached 85.08 at $2.5, but it was seeded from a prior submission proof, so it is not a from-scratch result and is not used here. Harness baseline: 80.86 and 79.62 at $2.5.

**Verdict.** The packet and harness are the big lever: stock Codex scores 72.5 to 76.8 on SKI against 80.86 for the harness. The packet alone added about 4.3 points between 1b and 1c.
