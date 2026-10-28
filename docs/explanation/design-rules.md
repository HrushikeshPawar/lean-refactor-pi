# About the design rules

Two sets of rules shape the code. The final-shape plan lists five rules for how the code is built. The project's learned rules fix what a run may and may not do. This page states each rule and the reason behind it.

## The five rules of the final-shape plan

The plan in `docs/PLAN-final-shape.md` opens with one idea, one path per behavior, and states five rules that apply to every change.

1. **A behavior has one path.** There is no try-A-then-B and no autodetection of optional features. When two paths exist, a failure in the first quietly runs the second, and nobody can say which one produced a given proof. The Lean runtime shows the rule at work: a configured Lean session that refuses a check makes the check inconclusive, and the harness does not fall back to a cold compile ([Lean runtime](lean-runtime.md)).
2. **Configuration numbers live once and are required.** Each number sits in `models.yaml` or `pyproject.toml`, and code carries no default for it. `spend.ts` throws if `ARENA_LIMIT_USD` is missing. A default in code is a second copy that drifts from the file, and a missing value should fail at start, not months later in a budget table.
3. **Validate at boundaries and trust typed data inside.** The boundaries are CLI arguments, config parse, provider replies, the Lean process, and files from outside. `arena run` checks its arguments before any spend, and `open_run` rejects a run directory without the current `run_schema`. Code past those points does not re-check, so a guard in the middle of the code means a boundary is missing.
4. **A removed feature removes everything it owned.** Its text, numbers, tests and docs go in the same change. Each removed flag first gets a line in `docs/history/RESULTS-v9-flags.md` with the runs that used it and the verdict. The reason is that dead text still reaches the model, and a dead number still gates a test.
5. **Readers of older run shapes live in `addons/legacy-runs`.** The core reads only run directories stamped with the current schema. This keeps one reader per ledger file and keeps old formats out of the code that decides what a run spends.

The plan also fixes the tree. The core is `arena/`, `packages/arena-pi/` and `agent-text/`. The addons are `addons/*`. Finished experiments are records in `experiments/`, and nothing imports them. The docs follow the four Diataxis modes, and old material sits under `docs/history/`. [The architecture page](architecture.md) shows how the first two connect.

## The project's learned rules

The project's `CLAUDE.md` lists four more rules under "Learned rules".

- **Every run starts from scratch.** A run never seeds from a prior submission's proof, a previous run's graph, or a seed file. Each run begins at the pinned reference proof, as `campaign.init` writes it. The project states this as its from-scratch requirement, and a seeded run cannot show what the harness finds on its own. The flags `--seed-proof`, `--seed-run` and the campaign seed options were removed in the final-shape work for this reason.
- **One total budget of 2.5 dollars, with no per-actor or per-island caps.** [The budget rule](budget-rule.md) gives the details.
- **Fallbacks and previous-run readers stay out of the core.** If a feature needs one, it goes in a separate script or an addon. The campaign `--fallback-model` option was removed for this reason, because rerunning a row on another model from the old graph is a hidden second path.
- **Push after every commit.** Each commit goes to the origin remote. This one governs the workflow and not the harness.

## One more rule from the operator notes

The harness measures, and the agent refactors. The code does not run closer sweeps, mechanical golf, or automatic optimizers over a proof to find shorter text. The operator's notes record the decision, and the results record the evidence: a sweep of about 336 closer variants and a later sweep of about 13,500 checks over eight rows found no gain on the current proofs ([results history](results-history.md)).

## How the rules interact

The rules reinforce each other. One path means one place to put the validation. Required configuration means the validation has something to check. A removed feature that takes its numbers with it keeps the configuration file honest. The cost is that a change which would be a quick fallback elsewhere becomes a deletion or a hard stop here, and some runs end with `lean_unhealthy` where a more forgiving harness would have kept spending.
