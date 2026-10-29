# Plan: cleanup and refactor before the code submission

Superseded on 2026-10-27 by `docs/PLAN-final-shape.md`. Step 0 below is parked there in Appendix B.

Status: written 2026-10-25, not started. Owner picks this up later.
Deadline (organizers, 2026-10-25): proof and code submissions close **Nov 3, 2026 AoE**; tech report on OpenReview by
Nov 8. The full benchmark is 60 hidden problems, so harness behaviour on unseen rows outweighs golfing the 15 known ones.

Order of work: Step 0 (packet rules from the 2026-10-27 meta hunt) first, behind a flag and A/B'd on one row; then the
cleanup Steps 1-4; the final codebase is what remains after Step 3 plus the Step 4 package.

## Step 0: packet rules from the 2026-10-27 meta hunt

Evidence: about 13.5K primary-toolchain Lean checks (`research/automation-sweep/sweep.py`, outputs in
`runs/analysis/automation-sweep/`) and minion route searches on SKI, CCS, Wick and EM found nothing better than
v9-submission-b. What they measured is general and belongs in the agents' packet (agent-text, numbers computed per row):
- **Automation has a fixed price.** One `grind` or `aesop` call costs about 300+ heartbeats whatever its hints
  (`grind only`, solvers off and split limits barely change it). Show the row's `heartbeats_per_token` (already in
  `scoring.exchange_rates`) as "one automation call ≈ N tokens on this row" so agents judge it per row (SKI ≈ 97 tokens,
  Fsub ≈ 2).
- **Paid on every goal.** Tactics under `all_goals`, `<;>`, `any_goals` or `try` cost on every goal, even when they fail;
  `simp ... at *` over many goals is a common hidden cost.
- **Explicit hints keep automation cheap.** Deleting a cheap explicit step (`subst_vars`) made the next automation call
  pay much more (Fsub 71 → 64 tokens but heartbeats doubled).
- **Library work is free; only declarations above the theorem exist.** Citing a lemma costs 1 token and a few heartbeats.
- **Price skeletons first.** A `sorry` skeleton's tokens and heartbeats bound the final proof; a route whose skeleton is
  not clearly cheaper than the best is dropped before filling.
- **Fixed floor and hidden instance costs.** Elaborating the statement alone is a fixed share of every proof's heartbeats
  (variational row: 550 of ~1400), so tell agents the row's floor. Terms that force typeclass search (a hand-written `•`
  on a custom inner-product space cost ~310) are invisible in tokens but large in heartbeats: prefer lemmas that build
  the term (`IsTestFunction.smul_right`).
- **Per-stage cost table.** Measuring prefixes ending in `sorry` gives each stage's tokens and heartbeats; the scratch
  tool should offer it so agents attack the costliest stage, not the longest one.
Ship as one flag, A/B on one known row at $0.5, keep only if it does not lose.

## Why

The harness grew by experiment (v5 to v9): every idea landed behind a flag or as a side module, and few were removed
when a run showed they did not help. The competition submission ships this code, so a reader must be able to follow the
path a real run takes without wading through dead branches. Size today: about 45K lines in `arena/` plus the pi
extension; the largest files are `campaign.py` (5.2K), `tools.py` (2.8K), `orchestration.py` (2.8K),
`lean_session.py` (2.1K).

## Rules for the cleanup

- Decide from run evidence, not taste: a flag stays only if a run showed it helps, or the submission path needs it.
- One verifiable unit at a time (one flag or one module per commit), fast suite plus the golden session green after each.
- Delete, do not deprecate: callers migrate in the same commit; no compatibility shims.
- Model-facing text stays in agent-text; removing a feature removes its templates, numbers and README budget rows too.
- Keep the experiment record: before deleting a flag, write one line in `docs/RESULTS-*.md` saying what it was, the
  runs that tested it, and the verdict, so the knowledge survives the code.

## Step 1: inventory (minion, read-only)

Produce a table with one row per flag, module and tool:

| Item | Where | Default | Used by a real run since v8? | Evidence (runs, scores) | Verdict |

Start list (from `arena run` options and the module list):
- Run flags: `--golf`, `--no-golf` (already a no-op), `--cards`, `--open-track`, `--code-mode`, `--code-open`,
  `--merge-worker`, `--seed-run`, `--seed-proof`, `--worker-model`, `--workers`, `--allow-peak`, `--no-skill`,
  `--preflight`, `--resume-run`, `--compact-at-tokens/--compact-keep-tokens`.
- Modules to check for live callers: `salvage.py`, `recovery_proofs.py`, `recovery_usage.py`, `replay.py`,
  `merge_recipe.py`, `golf.py`, `patterns.py`, `routes.py`, `plans.py`, `step_goals.py`, `goalstate.py`, `evidence.py`,
  `provenance.py`, `memory.py`, `codex_limits.py`, `skill.py`, `experiments.py`.
- Side trees: `tools/modal`, `tools/golf`, `tools/audits`, `research/`, `experiments/codex-oob` (uncommitted),
  `.scratch/`. `research/automation-sweep/` (2026-10-27, uncommitted) is research only: keep its REPORT/notes as the
  record, keep it out of the submission path.
- Dead-code scan: `vulture` plus a coverage run of the fast suite and one golden session; list functions no test and
  no run path reaches.

## Step 2: decisions (owner)

The owner marks each row keep / delete / move-out-of-submission. Likely calls, to confirm:
- Keep: Sol + DS team path, islands, trim, merge, idea log, cost ledger, Lean session, submit tooling.
- Probably delete or move out: OpenCode, Modal/open-track tooling (if the open track is dropped), golf mode if the
  campaign never uses it, old recovery paths superseded by run_control, codex-oob experiment.
- Decide after more runs: `--code-mode` / `--code-open` (one SKI run so far), `--cards`.

## Step 3: delete and simplify (one commit per item)

Order: flags with no evidence first (smallest blast radius), then whole modules, then large-file splits.
Split candidates once dead code is gone: `campaign.py` (packet/prompt building vs run state vs submission),
`tools.py` (one module per tool), `orchestration.py` (jobs, islands, merges, cards).

## Step 4: submission package

- A short README for the submission: what a run does, the one command, the models, the budget rule.
- Tests trimmed to what the kept code needs; fast suite under a minute.
- No experiment flags in the default help text; secrets only via `.env`.

## Done when

- Every remaining flag has a results line and a reason to exist.
- Fast suite and golden session green; one real $2.5 run on a known row reproduces its baseline within noise.

## Status after the submission cleanup pass (2026-10-29)

Superseded by `docs/PLAN-final-shape.md`; see its status section.

- Step 0 (packet rules): left for owner. It changes agent-facing text and needs an A/B run.
- Step 1 (inventory): done in effect by T01 to T05. A module scan finds no `arena/*.py` file without a live importer. `vulture` is not installed, so a full dead-function scan is left for owner.
- Step 3 (delete): the flags and modules in the start list (`--golf`, `--open-track`, `--seed-*`, `--merge-worker`, `--no-skill`, golf, Modal tooling, `tools/audits`, `.scratch`) are done on the stack. Large-file splits are left for owner (T19 to T21).
- Step 4 (package): done by T23 (README and docs set); the fast suite is 1071 passed in under 15 s.
- Open flags `--cards` and `--code-mode`: left for owner, a decision after more runs.
