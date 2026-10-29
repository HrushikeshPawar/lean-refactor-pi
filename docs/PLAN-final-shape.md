# Final shape plan for the mega-run and the code submission

This program turns the harness into a small core that runs one theorem, a campaign of theorems and the submission build, with every optional tool outside it.
The operator gets one frozen commit that runs three lanes on Codex and OpenCode Go accounts, and an organizer gets an archive whose README regenerates the proofs.
The rule it enforces is one path per behavior. The core has no fallbacks, no readers of older run shapes and no optional integrations, and those live in `addons/` or `experiments/`.
Tickets in order are T00, the subtraction tickets T01 to T09, the core-shape tickets T10 to T12, the run-path tickets T13 to T16, the rehearsal T17, the code-mode trial T18, the optional splits T19 to T22, the docs T23 and the freeze T24.
Code freezes on Oct 31 2026 at 20:00 IST, because the archive must be the code that produced the proofs. A ticket not merged by then is dropped, not done later.
It supersedes `docs/PLAN-cleanup-for-submission.md`, whose Step 0 packet rules are parked in Appendix B.

## How to read this

One box is one unit of work. Every box names the evidence that checks it. A nested box is a sub-step of the box above it. Check a box only when its evidence exists, a file, a log line, a screenshot, a test run, or a SHA. The body is a how-to. The appendices explain and record.

The program runs `skills/poteto-mode/playbooks/autopilot-stack.md` from the installed plugin. The root keeps one linear GitButler stack of branches `v10/NN-slug` on top of `main` at tag `v9`. The operator lands the stack. T00, T06, T12, T13, T14, T16, T17, T23 and T24 are the operator's items and stop at stack-ready for review in chat.

Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

In this repo a PR is a ticket branch. Each ticket is one GitButler branch with one or more commits, pushed with `but push` under the standing push-after-ticket permission. The v10 stack becomes pull requests with `but pr` only when the operator asks. Trunk for a ticket is the head of its parent ticket, and trunk for T01 is tag `v9`. A screenshot here is the lane's saved terminal output, and a video is an asciinema cast. The tier on each title decides cuts. P0 must land before the freeze. P1 lands if the rehearsal leaves time. P2 lands only if it is green by Oct 31 12:00 IST.

The final tree has four parts, and every ticket moves code toward it.

- The core is `arena/`, `packages/arena-pi/` and `agent-text/`. It runs a theorem, a campaign and the submission build, and it sets up workspaces. It reads only run dirs stamped with the current `run_schema`.
- `addons/` holds tools the operator keeps using, each with its own entry point and README. They are `addons/dashboard`, `addons/langfuse`, `addons/accounts`, `addons/legacy-runs`, `addons/lean-bench`, `addons/check` and `addons/hybrids`. An addon may import the core. The core never imports or names an addon, and a fast test enforces that from T12 on.
- `experiments/` holds finished experiments as records with results. Nothing imports them.
- `docs/` holds the Diataxis set, with old material under `docs/history/`.

Five rules apply to every ticket. A behavior has one path, so there is no try-A-then-B and no autodetection of optional features. Configuration numbers live once in `models.yaml` or `pyproject.toml` and are required, so code carries no default for them. Validation happens at boundaries, meaning CLI arguments, config parse, provider replies, the Lean process and files from outside, and internal code trusts typed data. A removed feature removes its text, numbers, tests and docs in the same ticket. Anything that reads a run dir written by older code lives in `addons/legacy-runs`.

## Program checklist

### Arm the program

- [ ] State the protocol and this plan to the operator, then stop. Start execution only on the operator's explicit go.
- [ ] On the operator's go, write this exact text into the standing orders and restate it in your todolist. "Plan docs/PLAN-final-shape.md. Tickets T00 to T24 in plan order, one GitButler branch v10/NN-slug each, stacked linearly on main at tag v9. One path per behavior, no fallbacks or old-run readers in the core, optional tools in addons. Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. The root appends verified tickets to the stack and the operator lands it. Done when T24 has tagged the frozen mega-run commit and every P0 ticket is checked."
- [ ] Read these from the installed plugin at program start. Re-read them at every tick.
  - [ ] `skills/poteto-mode/playbooks/autopilot-stack.md`
  - [ ] `skills/poteto-mode/playbooks/autopilot-full.md`
  - [ ] `skills/swarm/SKILL.md`
  - [ ] `skills/poteto-mode/playbooks/opening-a-pr.md`
  - [ ] `skills/deslop/SKILL.md`, `skills/no-comments/SKILL.md`, `skills/technical-writing/SKILL.md`, `skills/unslop/SKILL.md`, `skills/interrogate/SKILL.md`, `skills/blast-radius/SKILL.md`, `skills/show-me-your-work/SKILL.md`, `skills/principle-boundary-discipline/SKILL.md`
  - [ ] The repo's GitButler skill for every version-control step, the project `CLAUDE.md` learned rules, and the owner memory notes `final-shape-decisions.md`, `runs-from-scratch.md`, `no-mechanical-closers.md`, `kill-by-pid-only.md`, `rm-explicit-paths.md`, `test-budget.md`, `minion-models.md`.
- [ ] Arm the hourly audit tick as a real `/loop` in dynamic mode, which schedules its own wake-up rather than blocking on a sleep. Never leave the cadence to memory.
- [ ] Use this tick prompt, verbatim. "Re-read the execution playbook from the installed plugin and the standing objective. Audit the operation against both and fix drift in this tick. Probe every active lane and judge progress by side effects only. Stand down a stuck lane and dispatch its replacement now. Then post a short status message to the operator in chat only when the audit found a tracked change that no earlier status message reported, such as a PR opened, a code-ready head, a round launched or closed, a verdict, a merge, a stuck agent and the action taken, a blocker added or cleared, or a decision only the operator can make. Name every such change and nothing else. Do not repeat a table, the merged list, or an unchanged blocker. If the audit found none, end the turn with no reply text. Either way, log this tick's row in your decision trail. The row names the items reported, or none."
- [ ] On the operator's hold or stand-down, send every owner a zero-writes order at once.
- [ ] Keep the decision trail at `.audit/final-shape.tsv` per the show-me-your-work skill, one row per decision.

### Spawn owners

- [ ] Spawn one owner per ticket with the full lifecycle the execution playbook names. Owners are `pstack:poteto-agent` on `sonnet`, or `haiku` for pure moves and deletions, per the owner's minion rule. T10, T11, T12 and T14 owners run at high effort because they change run behavior. Owner briefs forbid every `git` and `but` write command, `git stash` and worktree isolation. The root does all GitButler writes.
- [ ] Follow this dependency graph. Start dependent work only after its parent merges, or base it on the parent branch when the execution playbook stacks.
  - [ ] T00 is first and alone. It merges the v9 stack to `main`.
  - [ ] T01 to T16 follow in order after T00, because they all touch `arena/cli/run.py`, `arena/campaign.py` or `packages/arena-pi/extensions/arena.ts`.
  - [ ] T23 drafts in parallel from T07 onward as docs-only edits and stacks after T16.
  - [ ] T17 after T16. T18 after T17.
  - [ ] T19 to T22 after T18, only while the P2 window is open.
  - [ ] T24 after the last merged ticket.
- [ ] Hold the file boundaries. T23 touches only `README.md`, `docs/**`, `addons/*/README.md`, `experiments/*/README.md` and `.env.example`. T17 and T18 touch no tracked file and write only under `runs/`. Every other ticket touches only the files its Files block names, plus tests, agent-text entries and docs of the code it removes or moves.
- [ ] Hold the review gate. T00, T06, T12, T13, T14, T16, T17, T23 and T24 change what the operator types or reads. They wait for the operator's review in chat with screenshots and a video before merge.
- [ ] Never start a quota-spending run except in T17 and T18, and only on the operator's go for each.

### PR mechanics, for every PR

- [ ] Resolve the forge once. This repo uses GitButler, so the root uses `but` for branch, commit, push and, when the operator asks, `but pr`. `gh` is for read-only status. Record the choice in the trail.
- [ ] Create the ticket branch with `but` as `v10/NN-slug`, stacked on its parent ticket. Never draft. Open pull requests ready, per **Opening a PR**, only when the operator asks for them.
- [ ] Run `uv run ruff check`, `uv run ty check` and `cd packages/arena-pi && npm test` once before the push. Push with hooks on.
- [ ] Run `/deslop` before each commit and `/no-comments` before review.
- [ ] Triage every review-bot and security-reviewer comment per `../references/bugbot-triage.md`. This repo has no bots today, so record "no bot comments" when none exist.
- [ ] Before the code-ready report and babysit, and again after merge prep, record the base and head SHAs prepared by the topology owner under the execution playbook.
- [ ] Every ticket that removes a flag, module or branch first writes one line per item into `docs/history/RESULTS-v9-flags.md` with the runs that tested it and the verdict.
- [ ] Every commit message follows `type(scope): summary` and ends with the session attribution lines.

### Verdict and merge, for every PR

- [ ] A full swarm runs once, at the code-ready head. Another full swarm runs only for new behavior, a redesign, or a large new diff. A rebase, a merge-conflict resolution, or a minor fix gets a single verifier at the new head. Run each full swarm per `skills/swarm/SKILL.md`. One gates lane. The ten live lanes from the PR's **Verify, live** block. The perf lane from its **Verify, perf** block. Two or more audit lanes, each with its own focus, that read the diff and the receipts and distrust the PR body. The root audits the receipts in the merge-ready report before the verdict.
- [ ] Swarm workers run on `sonnet`, the owner's minion rule, not the swarm default. One audit lane on every ticket checks the five rules in How to read this against the diff.
- [ ] Clean only when every lane is `PASS`. Findings go back to the owner, including a defect that a lane filed as a note. A new head gets a fresh verdict, except for results that stay valid under the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends each clean ticket to the linear v10 stack in dependency order with `but`, records head SHA, base SHA and patch-id, and re-verifies any link whose patch-id changes. The operator lands the stack bottom-up.
- [ ] Run `/interrogate` on T03, T10, T11, T12 and T14 before their verdict, because they delete or change run-path behavior.

### Boot recipe, for every live lane

Each live lane runs in its own export at the PR head. The repo's GitButler workspace forbids worktree isolation (owner note `no-worktree-minions.md`), so a lane exports the commit instead of adding a worktree. Drive through the skill path or exact commands recorded in this boot recipe.

- [ ] `git fetch origin v10/NN-slug && mkdir -p /tmp/swarm-<pr-id>/worker-<n>/src && git archive <head SHA> | tar -x -C /tmp/swarm-<pr-id>/worker-<n>/src`. For the trunk side use the parent head SHA into `/tmp/swarm-<pr-id>/worker-<n>/trunk`.
- [ ] In the export run `ln -s /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/workspaces workspaces`, `mkdir -p runs && ln -s /mnt/SharedDrive/ActiveProjects/lean-refactor-pi/runs/cache runs/cache`, `uv sync`, and `(cd packages/arena-pi && npm ci)`. Before T08 copy the checkout's `vendor/` contents in. From T08 on run `uv run arena fetch-official`.
- [ ] Deliver input only through the `arena` CLI, addon entry points, `uv run pytest` and `npm test` from the export. Read-only diagnostics are `free -g`, `uv run arena lean status`, `ps -o pid,rss,cmd -p <pid>`, and the run directory files. Lanes that start Lean take `flock /tmp/swarm-lean.lock` so only one runs at a time, and the machine stays idle of real runs during a swarm (owner note `lean-gate-practice.md`).
- [ ] Save every screenshot to `/tmp/swarm-<pr-id>/worker-<n>/<slug>.png` and return the paths with the report. In this repo the saved artifact is the lane's terminal output as `<slug>.txt` in the same folder, and a `.png` render is made only when the operator asks for images.

## Merge the v9 stack to main and push it (T00, P0)

**Depends on.** None. The operator asked for this before the refactor starts.

**Files.**

- [ ] Edit no tracked file. The ticket moves branches only.
- [ ] Leave untracked `experiments/`, `research/automation-sweep/`, `docs/PLAN-cleanup-for-submission.md`, `docs/PLAN-final-shape.md`, `AGENTS.md` and `CLAUDE.md` alone. T07 and T23 commit or ignore them.

**Build.**

- [x] Push `v9/09-qwen-modal` and `v9/10-code-mode` with `but push`, so all ten v9 branches exist on `origin`. Done 2026-10-28.
- [x] Commit `348e34e2` `fix(tests)` on `v9/10-code-mode`: `FakeRun` passes `--allow-peak`, because its provider is scripted and the peak guard failed 5 of 9 golden tests in OpenCode Go peak hours. This is the one tracked-file edit in T00, by owner order.
- [x] Open one pull request of the v9 stack top into `main`, the same shape as the v8 merge in PR #2, and let the operator merge it. PR #3, opened with `gh pr create` since `but pr` opens one PR per stacked branch.
- [x] After the merge, tag the merge commit `v9` and push the tag. Merge `aa788650` (PR #3), annotated tag `v9` pushed 2026-10-28.

**You see.**

- [ ] `git log --oneline origin/main -1` shows the v9 merge commit, and `git rev-parse v9` equals it.
- [ ] `git branch -r` lists `origin/v9/01-golf-mode` through `origin/v9/10-code-mode`.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [x] The fast suite passes at `36cd202d`, whose tree equals the merge tree: 1033 passed, 115 skipped, 10–12 s, five runs.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Run the fast suite at `v9/10-code-mode` head and at the merge commit. Save `fast.txt`. Pass when both pass with the same test count.
- [x] Lane 2. Golden session switched off by the owner on 2026-10-28; the slow end-to-end tests are recreated in v10. The fast suite stands in: 1033 passed in 5 parallel runs at `36cd202d`.
- [x] Lane 3. Ran `tests/test_v8_e2e.py`: 3 of 3 passed at `aa7a23b5`. The owner then deleted the file in T00 as v8-era tests; later lanes run `tests/test_runner.py` slow instead.
- [ ] Lane 4. Run `npm test` in `packages/arena-pi`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Run `git diff v9/10-code-mode <merge SHA> --stat`. Save `tree-diff.txt`. Pass when the diff is empty.
- [ ] Lane 6. Run `git archive v9 | wc -c`. Save `archive-size.txt`. Pass when the size is within 1 MB of the 18.6 MB the mega-run inventory measured.
- [ ] Lane 7. Run `uv run arena --help` and `uv run arena run --help`. Save `cli.txt`. Pass when both exit 0.
- [ ] Lane 8. Run `uv run arena campaign --dry-run --prefix t00 --rows Core.InitsUpdatesComm --profile subscription --replicates 1 --limit-usd 2.5 --cards`. Save `dry.txt`. Pass when exit 0 and the plan shows zero spend.
- [ ] Lane 9. Run `uv run arena text budget` and diff it with the table in `agent-text/README.md`. Save `budget.txt`. Pass when there is no diff.
- [ ] Lane 10. Run `git ls-remote --tags origin v9`. Save `tag.txt`. Pass when the tag points at the merge commit.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds at the v9 top branch and at the merge commit.
- [ ] Probe. `/usr/bin/time -f %e uv run pytest -q -p no:cacheprovider`, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk wall seconds first.
- [ ] Rule. The merge commit fails when its median is above 1.1 times trunk, since the trees are identical.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 5 and lane 10 screenshots into `docs/history/media/T00-review-tree.txt`.
- [ ] Record a 30 to 60 second video of `git log --graph --oneline -15 origin/main` as `docs/history/media/T00-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [x] The operator merges the v9 pull request. The root tags `v9`. Done: `aa788650`.

## Delete dead flags, dead functions and unread writes (T01, P0)

**Depends on.** T00.

**Files.**

- [ ] Edit `arena/cli/run.py` to drop `--no-golf` (line 560), `--prompt-file`, `--no-skill` and the `--compact-at-tokens` and `--compact-keep-tokens` options. Model-level compaction in `models.yaml` stays.
- [ ] Edit `arena/models.py` to drop `high_price` and `high_context_threshold` (lines 183 to 187) and `cap_exposure_report`.
- [ ] Delete `arena/lean_repl.py` and its wiring in `arena/lean_session.py` and the CLI, because `REPL_ENABLED = False` has disabled it since v6.
- [ ] Delete `packages/arena-pi/extensions/truncation.ts`.
- [x] Moved to T12. The `state.json` writer `campaign.write_state` stays for now: `viewer_data.hub_row` reads `best`, `leading_unverified` and `checking` from it, and the last two exist in no other run file (found in T01, 2026-10-28).
- [ ] Delete the test-only hooks `ARENA_FROZEN_ROWS` and `submission_barrier` and the tests that set `ARENA_ISLANDS`.
- [ ] Delete each confirmed-dead function in section 2.1 of `~/.claude/orchestrate/final-shape/inventory/B-modules.md` and each test-only function in section 2.2, with their tests.

**Build.**

- [ ] Remove each item in its own commit, from the smallest blast radius up.

**You see.**

- [ ] `uv run arena run --help` no longer lists the removed options.
- [ ] `rg -n "lean_repl|REPL_ENABLED|cap_exposure_report|ARENA_FROZEN_ROWS|submission_barrier" arena packages tests` prints nothing.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Run the fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures and its test count drop equals the deleted tests.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test` in `packages/arena-pi`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. `uv run ruff check` and `uv run ty check`. Save `lint.txt`. Pass when there are no findings that trunk lacks.
- [ ] Lane 6. Grep the removed names across `arena`, `packages`, `agent-text` and `tests`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. Diff `uv run arena run --help` and `uv run arena campaign --help` between trunk and head. Save `cli.txt`. Pass when the diff shows only the removed options.
- [ ] Lane 8. Campaign dry run on `Core.InitsUpdatesComm` and `Cslib.SKI.parallelReduction_diamond`. Save `dry.txt`. Pass when both packets certify and spend is zero.
- [ ] Lane 9. Run `uv run arena lean status` after lane 8, then `uv run arena lean stop`. Save `lean.txt`. Pass when no REPL process appears and the service stops cleanly.
- [ ] Lane 10. Count `except Exception`, `fallback` and `legacy` hits in `arena` and `packages/arena-pi/extensions` at trunk and head with `rg -c`. Save `core-rules.txt`. Pass when no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T01 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/01-dead-code` to the stack. The operator lands the stack.

## Delete golf, mechanical and agent mode (T02, P0)

**Depends on.** T01.

**Files.**

- [ ] Delete `arena/golf.py`, `arena/cli/golf.py`, the `arena golf` registration at `arena/cli/__init__.py:106`, and `tools/golf/dd.py`.
- [ ] Edit `arena/cli/run.py` to drop `--golf` and `--workers` and the golf branch at line 679.
- [ ] Edit `arena/orchestration.py` lines 1919 to 1945, `arena/team_reply.py` lines 146 to 170 and `arena/protocol.py` lines 153 to 156 to drop `open_requests`.
- [ ] Edit every golf writer and reader in the core, including `arena/campaign.py:2022` and `:4819`, `arena/summary.py:577-579` and `arena/viewer_data.py:217` and `:845`. Reading old golf runs is `addons/legacy-runs` work in T12.
- [ ] Delete `agent-text/packet/golf-start.md`, `golf-team.md` and `golf-worker.md` with their `shown.yaml` and `numbers.yaml` entries, and regenerate the README budget table.
- [ ] Delete `tests/test_golf.py`, `tests/test_golf_mode.py` and `tests/test_golf_fixes.py`, moving any cards case into `tests/test_patterns.py`.

**Build.**

- [ ] Commit the mechanical golf removal first, then agent golf mode, then `open_requests`.
- [ ] Write the golf verdict lines from runs `golf-ds-01`, `golf-ds-02-cards` and `golf-sol-01`.

**You see.**

- [ ] `uv run arena golf` exits with an unknown-command error.
- [ ] `rg -n "golf" arena packages agent-text` prints nothing.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_text.py` passes with the regenerated budget table. Run `uv run pytest -q -p no:cacheprovider tests/test_text.py tests/test_patterns.py`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures and the count drop equals the golf tests minus moved cases.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 6. `rg -n "golf|open_requests|--workers" arena packages agent-text tests`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. CLI help diff. Save `cli.txt`. Pass when only `golf`, `--golf` and `--workers` disappear.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both packets certify and the Sol packet has no golf section.
- [ ] Lane 9. `uv run arena text budget` against the README. Save `budget.txt`. Pass when there is no diff.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T02 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/02-no-golf` to the stack. The operator lands the stack.

## Delete seeding, baselines and the fallback model (T03, P0)

**Depends on.** T02.

**Files.**

- [ ] Delete `arena/seed.py`, `agent-text/messages/prior-work.yaml` and `tests/test_seed.py`.
- [ ] Edit `arena/cli/run.py` to drop `--seed-run` and `--seed-proof`.
- [ ] Edit `arena/cli/campaigns.py` to drop `--seed-proofs` (lines 256 to 286, 960, 1021 to 1028), `--baseline`, `--submission-cold`, `--fallback-model`, `--codex-max-pct` and the usage-limit fallback that reruns a row on another model from the old graph (about 140 lines around line 632).
- [ ] Delete `arena submission`, `arena/submission.py` and `tests/test_submission.py`, and `arena experiment` with `arena/cli/experiment.py` and `tests/test_matrix.py`.
- [ ] Edit `tests/test_campaign.py` and `tests/test_submit.py` cases that reference removed options. `arena/codex_limits.py` stays until T14 moves it to `addons/accounts`.

**Build.**

- [ ] Commit the seed flags first, then the campaign seed and fallback paths together, because the fallback uses `seed_run`, then the two old builders.
- [ ] Write the seeding and fallback verdict lines.

**You see.**

- [ ] `uv run arena run --help` lists no seed option, and `uv run arena campaign --help` lists no `--seed-proofs`, `--baseline` or `--fallback-model`.
- [ ] `rg -n "seed_run|seed_proof|load_seed_proofs|load_baseline|fallback_model" arena packages` prints nothing.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_campaign.py` gains a case asserting a campaign plan has no seed field and no second model on any run spec. Run `uv run pytest -q -p no:cacheprovider tests/test_campaign.py`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures and the count drop equals the deleted tests.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 6. Grep the removed names. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. CLI help diff for `run`, `campaign` and the command list. Save `cli.txt`. Pass when only the removed commands and options disappear.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both packets certify and the printed run specs carry no seed.
- [ ] Lane 9. `uv run arena submit --name t03-check --runs v9-sol-ski-01 v9-sol-ccs-01 --no-hybrids` into a scratch name under `runs/submission/`. Save `submit.txt`. Pass when both rows select a candidate and spend stays at or below 3.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when the `fallback` count drops and no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T03 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/03-no-seeding` to the stack. The operator lands the stack.

## Delete the unused merge worker without touching merge jobs (T04, P0)

**Depends on.** T03.

**Files.**

- [ ] Delete `--merge-worker`, `arena merge`, `merge_once` and `merge_batch`, the live merge panel in `arena/cli/live.py`, and `tests/test_merges.py` with the merge-worker cases in `tests/test_graph.py`.
- [ ] Delete `arena/merges.py` only if the blast-radius check shows no v9 merge-job caller. Otherwise delete only its merge-worker functions.
- [ ] Keep every v9 merge-job path, the `merge` delegate scope, `agent-text/packet/merge.md`, `agent-text/replies/merge.yaml`, and `merge_recipe.py` if merge jobs call it.

**Build.**

- [ ] Run the blast-radius skill on `arena/merges.py` and `arena/merge_recipe.py` first, and write the caller list into the trail.
- [ ] Remove the merge-worker paths in one commit.

**You see.**

- [ ] `uv run arena merge` exits with an unknown-command error.
- [ ] `rg -n "merge_once|merge_batch|merge_worker" arena packages` prints nothing, and `rg -n "scope.*merge" arena/orchestration.py` still matches.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_orchestration.py` merge-job cases pass unchanged. Run `uv run pytest -q -p no:cacheprovider tests/test_orchestration.py -k merge`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures and only merge-worker tests are gone.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass, including its merge-job step.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 6. Grep the removed names. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. CLI help diff. Save `cli.txt`. Pass when only `merge` and `--merge-worker` disappear.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both packets certify.
- [ ] Lane 9. Count merge-job rows in the golden-session run dir from lane 2. Save `merge-jobs.txt`. Pass when the count equals trunk's golden session.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T04 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/04-no-merge-worker` to the stack. The operator lands the stack.

## Move the open track out of the harness (T05, P0)

**Depends on.** T04.

**Files.**

- [ ] Edit `arena/cli/run.py`, `arena/orchestration.py` and `packages/arena-pi/extensions/arena.ts` to drop `--open-track`, `start_open_track`, `open_track_idle` and `ARENA_OPEN_TRACK`.
- [ ] Delete `agent-text/messages/open-track.yaml` and its numbers, and `tests/test_open_track.py`.
- [ ] Edit `models.yaml` to drop the three `modal-*` providers and the models `leanstral-modal`, `leanstral-modal-nothink` and `qwen38-modal`.
- [ ] Move `tools/modal/` to `experiments/open-track-modal/` with `research/modal-qwen-runbook.md` and a copy of `runs/qwen-replay/compare.md`.
- [ ] Create `experiments/open-track-modal/README.md` with question, setup, result and verdict, from section 2.5 of `~/.claude/orchestrate/final-shape/inventory/C-layout.md`.
- [ ] Edit `arena/code_open.py` to drop the Modal credential entry.

**Build.**

- [ ] Remove the flag and text in one commit, then the model entries, then the move.
- [ ] Replace the Modal workspace name in moved files with a placeholder.

**You see.**

- [ ] `uv run arena run --help` lists no `--open-track`.
- [ ] `rg -n "modal|leanstral|qwen38" arena packages agent-text models.yaml` prints nothing.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_models.py` and `tests/test_text.py` pass with the trimmed files. Run `uv run pytest -q -p no:cacheprovider tests/test_models.py tests/test_text.py`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures and only open-track tests are gone.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Lint and type check, with `experiments` added to `ruff.extend-exclude`. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 6. `rg -n "hrushikeshpawar96" .` in the export. Save `pii.txt`. Pass when there are 0 hits.
- [ ] Lane 7. CLI help diff. Save `cli.txt`. Pass when only `--open-track` disappears.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both packets certify.
- [ ] Lane 9. `uv run arena text budget` against the README. Save `budget.txt`. Pass when there is no diff.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T05 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/05-open-track-out` to the stack. The operator lands the stack.

## Trim models to two profiles and one source of numbers (T06, P0)

**Depends on.** T05.

**Files.**

- [ ] Edit `models.yaml` to keep `gpt-6.1-sol` on the Codex OAuth provider, `deepseek-v4.1-flash` on OpenCode Go, and `deepseek-v4.1-flash-or`, and to add `gpt-6.1-sol-or` on `openrouter-pin` with id `openai/gpt-6.1-sol`, prices 2.0, 10.0 and 0.1, `reasoning: true` and `compat.open_router_routing.only: [openai]`.
- [ ] Edit `models.yaml` to drop `gpt-6-luna`, `glm-5.3-flash`, `mimo-v2.6-pro`, the `primalabs` provider and the `presets` block with its stale `run_campaign.py` comment.
- [ ] Add a `profiles` block with `subscription`, which is Sol on Codex and DeepSeek on OpenCode Go, and `openrouter`, which is both on OpenRouter. `arena run` and `arena campaign` take a required `--profile`, and `--worker-model` goes.
- [ ] Add required run keys to `models.yaml` for `spend_limit_usd` (2.5), `stream_idle_s`, `outage_limit_ms` and `retry_base_delay_ms`. Delete every other copy, which is `ACTUAL_COST_THRESHOLD`, `SPEND_STOP_USD`, `DEFAULT_LIMIT_USD`, `MAX_LIMIT_USD` in three places and the two in `spend.ts`, plus the `?? 2000`, `?? 600000` and `?? 600` defaults in `arena.ts` and `spend.ts` and the copies in `pi_rpc.py:136` and `cli/run.py:886-887`.
- [ ] Edit `packages/arena-pi/extensions/*.ts` so each of those values is a required environment variable read once at session start, failing the session when missing.
- [ ] Edit `packages/arena-pi/extensions/outage.ts` lines 6 to 10 so an OpenRouter 402 credit error is a usage-limit stop.
- [ ] Edit `packages/arena-pi/extensions/thinking.ts` to drop `applyToolTurnEffort`, which exists only for MiMo.
- [ ] Delete about 14 tuning environment variables that override these numbers, per section 2 of `~/.claude/orchestrate/final-shape/inventory/E-fallbacks.md`.

**Build.**

- [ ] Add the profiles and the Sol OpenRouter entry first, then move the numbers, then delete the unused models and the MiMo hook.
- [ ] Keep OpenCode Go peak pricing and `tests/test_peak.py`, because the mega-run bills through OpenCode Go.

**You see.**

- [ ] `uv run arena run --help` shows a required `--profile` with two choices.
- [ ] `rg -n "2\.5\b" arena packages/arena-pi/extensions --glob '!*.test.ts'` finds no spend cap literal.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_models.py` gains cases that each profile resolves to its two entries with prices, and that a missing run key fails config parse. Run `uv run pytest -q -p no:cacheprovider tests/test_models.py`.
- [ ] `outage.test.ts` gains a case that an OpenRouter 402 classes as a usage limit, and `spend.test.ts` a case that a missing limit variable fails session start. Run `cd packages/arena-pi && npm test`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass and the run stops at the same spend as trunk.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures, including the new cases.
- [ ] Lane 5. Campaign dry run with `--profile subscription`. Save `dry-sub.txt`. Pass when the plan names `gpt-6.1-sol` and `deepseek-v4.1-flash`.
- [ ] Lane 6. Campaign dry run with `--profile openrouter`. Save `dry-or.txt`. Pass when the plan names `gpt-6.1-sol-or` and `deepseek-v4.1-flash-or` and spends nothing.
- [ ] Lane 7. Compare `gpt-6.1-sol-or` prices with the public catalogue at `https://openrouter.ai/api/v1/models`, read without a key. Save `prices.txt`. Pass when input, output and cache-read prices match.
- [ ] Lane 8. Remove `spend_limit_usd` from a copy of `models.yaml` and start the fake-provider session. Save `missing-key.txt`. Pass when start fails naming the key.
- [ ] Lane 9. `rg -n "luna|glm|mimo|primalabs|presets|worker_model" models.yaml arena packages`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 10. Core rule counts, plus a count of `??` and `||` defaults in `packages/arena-pi/extensions`, at trunk and head. Save `core-rules.txt`. Pass when the default count drops and no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and campaign dry-run wall seconds for two rows.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 5, lane 6 and lane 8 screenshots into `docs/history/media/T06-review-profiles.txt`.
- [ ] Record a 30 to 60 second video of `uv run arena run --help` and both dry runs as `docs/history/media/T06-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/06-profiles` to the stack. The operator lands the stack.

## Move experiments into their own folders and clear the tree (T07, P0)

**Depends on.** T06.

**Files.**

- [ ] Create `experiments/README.md`, one line per experiment.
- [ ] Track `experiments/codex-oob/`, delete `experiments/codex-oob/seeds/wick-v9-submission-b.lean` and the seeded Test 2 text in `LAUNCH.md`, and write its results into its README.
- [ ] Create `experiments/golf-mode/README.md`, docs only, from section 2.4 of the layout inventory.
- [ ] Move `research/automation-sweep/` to `experiments/automation-sweep/`, with copies of the three `runs/analysis/automation-sweep/*/REPORT.md` files.
- [ ] Move the OpenCode notes in `research/` to `experiments/opencode-v2/`.
- [ ] Move `research/strategy-bank/` builders to `experiments/strategy-bank/` and `cards.json` to `agent-text/cards.json`, updating `arena/patterns.py:33`, its docstring and the builders' output path. Keep `cards.yaml` only if a builder reads it.
- [ ] Move the nine result notes of `research/v7-probes/` to `docs/history/v7-probes/` and delete its scripts and raw logs.
- [ ] Delete `.scratch/`, `tools/audits/`, `replay3-report.txt` and `docs/H1.md`. Move every other v5 to v8 spec, plan, results and report in `docs/` to `docs/history/`.
- [ ] Edit `.gitignore` to dedupe `runs/` and `workspaces/` and add `.claude/`, `.codex/`, `.pi/`, `node_modules/`, `.ruff_cache/`, `vendor/`, `accounts.yaml`, `AGENTS.md` and `CLAUDE.md`.

**Build.**

- [ ] Do each move as its own commit, and fix every import of `arena` in moved scripts or delete the script.
- [ ] Each experiment README has four paragraphs. Question. Setup. Result with run ids. Verdict.

**You see.**

- [ ] The tracked top level is `README.md` after T23, `addons` after T12, `agent-text`, `arena`, `benchmark`, `docs`, `experiments`, `models.yaml`, `packages`, `pyproject.toml`, `tests` and `uv.lock`.
- [ ] `rg -n "research/strategy-bank" arena packages` prints nothing.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_patterns.py` gains a case that loads cards from `agent-text/cards.json`. Run `uv run pytest -q -p no:cacheprovider tests/test_patterns.py tests/test_cards_delivery.py`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. Campaign dry run with `--cards` on two rows. Save `dry-cards.txt`. Pass when the worker packet includes cards.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Parse each moved script with `uv run python -I -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" <file>` and run `--help` where it has one. Save `scripts.txt`. Pass when each parses and each `--help` exits 0.
- [ ] Lane 6. `rg -n "/mnt/SharedDrive|/home/hrushikesh|/run/media" --glob '!docs/history/**'` in the export. Save `paths.txt`. Pass when there are 0 hits.
- [ ] Lane 7. `git archive <head> | tar -t` and the archive size. Save `archive.txt`. Pass when the size is below the T00 size and no `.scratch`, `tools/` or `research/` path appears.
- [ ] Lane 8. `rg -n "seeds/|wick-v9-submission" experiments`. Save `seed-check.txt`. Pass when there are 0 hits.
- [ ] Lane 9. Link check of every relative link in `docs/**/*.md` and `experiments/**/*.md` with a short script. Save `links.txt`. Pass when every link resolves.
- [ ] Lane 10. `git status --porcelain` in the real checkout after the root commits. Save `status.txt`. Pass when only ignored local files remain untracked.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Archive bytes and fast-suite wall seconds.
- [ ] Probe. `git archive <sha> | wc -c` and `/usr/bin/time -f %e` on the fast suite, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when its archive is larger than trunk or its fast-suite median is above 1.2 times trunk.

**Review gate.** None. T07 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/07-experiments-layout` to the stack. The operator lands the stack.

## Replace the vendor submodules with a pinned fetch (T08, P0)

**Depends on.** T07.

**Files.**

- [ ] Delete `.gitmodules` and the gitlinks `vendor/lean-refactor` and `vendor/arena-space`.
- [ ] Create `arena/cli/fetch_official.py`, registered as `arena fetch-official`, which downloads the pinned revisions into ignored `vendor/` and verifies a SHA-256 per file. Pins live in `pyproject.toml` under `[tool.arena.pins]`.
- [ ] Edit `arena/vendor.py:13-31` and `arena/forbidden.py:12` to read from `vendor/` and to fail with the command to run when a file is missing.
- [ ] Edit `arena/cli/doctor.py:34-40` to check the fetched files instead of calling `git ls-tree`, so doctor runs without `.git`.

**Build.**

- [ ] Pin arena-space `56aa7b8f` and lean-refactor `a2372caa`, the SHAs the layout inventory recorded.
- [ ] Add `--revision` so Nov 1 can pull the Space revision that carries the hidden data.

**You see.**

- [ ] `uv run arena fetch-official` prints each file with its verified hash.
- [ ] `uv run arena doctor` passes in an export without `.git`.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_doctor.py` gains a case for a missing vendor folder that names the fetch command. Run `uv run pytest -q -p no:cacheprovider tests/test_doctor.py tests/test_forbidden_parity.py`.
- [ ] The whole fast suite passes. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk with submodules and at head after `arena fetch-official`. Save `fast.txt`. Pass when both have 0 failures.
- [ ] Lane 2. Golden session at head. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `diff -r` of the trunk and head `vendor/arena-space` files the harness reads. Save `vendor-diff.txt`. Pass when they are identical.
- [ ] Lane 4. Score the 15 proofs of `runs/pi-budget/v9-submission-b` with the local proxy at trunk and head. Save `scores.txt`. Pass when every row matches to 0.01.
- [ ] Lane 5. `uv run arena doctor` in an export with no `.git`. Save `doctor.txt`. Pass when it exits 0.
- [ ] Lane 6. Run `uv run arena fetch-official` twice. Save `idempotent.txt`. Pass when the second run downloads nothing and exits 0.
- [ ] Lane 7. Corrupt one fetched file and run doctor. Save `tamper.txt`. Pass when doctor names the file and exits non-zero.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both packets certify with the official denominators.
- [ ] Lane 9. Forbidden filter on the 15 proofs and on a proof containing `native_decide`. Save `forbidden.txt`. Pass when results match trunk.
- [ ] Lane 10. `git archive <head> | tar -t | rg "^vendor/"`. Save `archive-vendor.txt`. Pass when there are 0 entries.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Wall seconds of a cold fetch of the official files, and of `arena doctor`.
- [ ] Probe. Time `git submodule update --init` at trunk and `arena fetch-official` at head on empty folders, then `arena doctor` on both, interleaved twice.
- [ ] Baseline. Record the trunk submodule fetch and doctor time first.
- [ ] Rule. Head fails when the fetch takes more than 120 s or doctor is above 1.5 times trunk.

**Review gate.** None. T08 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/08-fetch-official` to the stack. The operator lands the stack.

## Make the tests self-contained (T09, P0)

**Depends on.** T08.

**Files.**

- [ ] Move `runs/baseline/Core_InitsUpdatesComm/arena-candidate-126.txt` to `tests/fixtures/` and edit `tests/test_engine.py:29`, `tests/test_runner.py:267` and `tests/test_golden_session.py:13`.
- [ ] Delete the `docs/packet-review-2026-10-18/` folder; its only test reader, `tests/test_v8_e2e.py`, was deleted in T00.
- [ ] Edit `tests/test_code_mode_session.py:96` to derive the repo root.
- [ ] Edit `tests/test_cli.py:77` and `tests/test_traces.py:343` to write under a temp dir, not `runs/pi-budget/`.
- [ ] Rename `tests/fake_opencode.ts` to `tests/fake_provider.ts` and edit `tests/pi_support.py:20`.
- [ ] Rename `tests/test_findings_v7_ski2.py` and `tests/test_plan_merge.py` to names that say what they test.

**Build.**

- [ ] One commit per fixture move, then the renames.

**You see.**

- [ ] The fast suite passes in a fresh export with no `runs/` folder at all.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The whole fast suite passes from an export without `runs/`. Run `uv run pytest -q -p no:cacheprovider` there.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head in exports without `runs/`. Save `fast.txt`. Pass when head has 0 failures and 0 fixture skips, and trunk shows the skips this ticket removes.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when it passes without the docs folder.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Snapshot `find runs -newer <stamp>` before and after the fast suite in the real checkout. Save `writes.txt`. Pass when the suite writes nothing under `runs/pi-budget`.
- [ ] Lane 6. `rg -n "fake_opencode|/mnt/SharedDrive" tests`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. Run the fast suite twice in a row. Save `repeat.txt`. Pass when both runs give the same counts.
- [ ] Lane 8. Force one failure, then run `uv run pytest -q --lf`. Save `lf.txt`. Pass when the rerun picks up only that failure.
- [ ] Lane 9. `ARENA_SLOW_TESTS=1 uv run pytest tests/test_lean_session.py`. Save `lean-slow.txt`. Pass when the result matches trunk.
- [ ] Lane 10. `uv run pytest --collect-only -q | tail -1` at trunk and head. Save `collect.txt`. Pass when the difference equals renamed and deleted tests only.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on the fast suite, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk value first.
- [ ] Rule. Head fails when its median is above 1.2 times trunk or above 90 s.

**Review gate.** None. T09 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/09-test-hygiene` to the stack. The operator lands the stack.

## Stamp the run schema and delete old-shape branches from the core (T10, P0)

**Depends on.** T09.

**Files.**

- [ ] Create `arena/run_dir.py` with `RUN_SCHEMA`, a typed `RunConfig`, a typed `Identity` (actor, session, job, activation, generation) and `open_run(path) -> RunConfig`, which raises `RunSchemaError` when `run_schema` is absent or different.
- [ ] Edit the init writer at `arena/campaign.py:894` to write `run_schema` into `run-config.json` and the first ledger row, and `arena/run_control.py:25` to use the same constant for `control.jsonl`.
- [ ] Edit every core reader of run config to use `open_run`, including `orchestration._run_config`, `pi_rpc.worker_launch`, `run_control.run_threshold` and `_projection`, and resume in `cli/run.py`. A corrupt config fails at start.
- [ ] Replace the 13 Python and 3 TypeScript reads of `ARENA_ACTOR_ID or "sol"` and sibling ids with one `Identity` built in `cli/protocol.py`, per site list D1 in the E inventory.
- [ ] Fix the writer at `arena/campaign.py:1968` to write `proof_id`, then delete the `proof_id or candidate_id` alias at its 17 reader sites and the `type or kind` key, per sites L8 and L9.
- [ ] Delete the old-shape branches L1 to L7 and L10 to L12 in the E inventory. These are the synthetic `legacy:` check id, `soft_cap_usd` and `hard_cap_usd` readers, the pre-v8 `cost-ledger.jsonl` settle path in `summary.py`, `cli/run.py` and `arena.ts:272-285`, the historical settlement replay, `orphan_stream`, the routes legacy order and the `read_session_info` stub.
- [ ] Delete the eight `getattr` duck-typing sites in `orchestration.py` by passing the typed objects.

**Build.**

- [ ] Add `run_dir.py` and the stamp first, then move readers to `open_run`, then `Identity`, then the writer fix, then the deletions, one commit each.
- [ ] Copy every deleted old-shape branch into `addons/legacy-runs/adapters_v7_v8.py` notes for T12, so the knowledge is kept outside the core.

**You see.**

- [ ] A new fake-provider run dir has `"run_schema"` in `run-config.json`.
- [ ] `uv run arena run ... --resume-run` on an unstamped old run dir fails with `RunSchemaError` naming the found and expected schema.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_run_dir.py` covers stamp written, stamp missing, stamp different and a corrupt config. A ledger-shape test asserts every event the campaign writes has `proof_id`. Run `uv run pytest -q -p no:cacheprovider tests/test_run_dir.py tests/test_orchestration.py tests/test_campaign.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Golden session at trunk and head. Save `golden.txt`. Pass when both give 9 of 9 and the head run's ledger has the same event kinds as trunk's.
- [ ] Lane 2. Read `run-config.json`, the first ledger row and one `control.jsonl` row of the lane 1 head run. Save `stamp.txt`. Pass when all three carry the same schema value.
- [ ] Lane 3. Resume an unstamped copy of `v9-sol-ski-01` in a scratch dir. Save `refuse.txt`. Pass when it fails with `RunSchemaError` and no model call happens.
- [ ] Lane 4. Kill the lane 1 head run by PID mid-session in a fresh copy and resume it with `--resume-run`. Save `resume.txt`. Pass when the resume works and spend is continuous.
- [ ] Lane 5. `rg -n "candidate_id|legacy:|soft_cap|hard_cap|orphan_stream|or \"sol\"" arena packages/arena-pi/extensions`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 6. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 7. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify.
- [ ] Lane 9. Fast suite and lint. Save `fast.txt`. Pass when 0 failures and no new lint findings.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when the `legacy` count is 0 in the core and no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Wall seconds of one `arena protocol` call, which every tool call pays, and golden-session wall seconds.
- [ ] Probe. Time 50 `arena protocol state` calls on the golden run dir at trunk and head, interleaved, and the golden session twice each.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when the protocol median is above 1.1 times trunk or the golden session above 1.2 times trunk.

**Review gate.** None. T10 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/10-run-schema` to the stack. The operator lands the stack.

## Give Lean one path, the session (T11, P0)

**Depends on.** T10.

**Files.**

- [ ] Edit `arena/engine.py:643` and `:690-697` so a session reply that is not ok raises `LeanInconclusive` for every request class, with no `cold-fallback` compile. Keep `force_cold()` for cold verification and the index build, which compile cold on purpose.
- [ ] Edit `arena/lean_session.py:2101-2103` and `:2117-2119` so `request()` raises `SessionError` when no session is configured instead of returning None.
- [ ] Edit `arena/cli/run.py:469-474` so a failed Lean lease ends the run before Pi starts, as `lean_unhealthy` with exit 75 and no spend, through the existing `stop_unhealthy`.
- [ ] Edit `arena/cli/campaigns.py:1184-1186` and `arena/scheduler.py:155-158` so a failed Lean hold aborts the campaign start.
- [ ] Edit `arena/engine.py:561-571` so `_lean_command` has one command, the direct binary, and raises when it cannot be found.
- [ ] Delete the starved-retry path at `arena/lean_health.py:288-299`, which only exists for cold fallbacks.

**Build.**

- [ ] Run the how skill on the Lean call path first and write the call graph into the trail.
- [ ] One commit per site, from the campaign hold down to the engine.

**You see.**

- [ ] `rg -n "cold-fallback|cold fallback" arena` prints nothing.
- [ ] Killing the Lean service during a fake run produces inconclusive checks, then a `lean_unhealthy` stop, never a cold compile.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_engine.py` gains a case that a refused session call returns inconclusive for a Sol full check. `tests/test_runner.py` gains a case that a failed lease exits 75 with zero spend. Run `uv run pytest -q -p no:cacheprovider tests/test_engine.py tests/test_runner.py tests/test_lean_health.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Golden session at trunk and head. Save `golden.txt`. Pass when both give 9 of 9.
- [ ] Lane 2. Golden session with the Lean service killed by PID after the third compile. Save `killed.txt`. Pass when the run records inconclusive checks, then stops `lean_unhealthy`, and no cold compile appears in the ledger.
- [ ] Lane 3. Start a run while the service socket is blocked. Save `no-lease.txt`. Pass when it exits 75 before any model call and spend is zero.
- [ ] Lane 4. Campaign dry run with the hold made to fail. Save `no-hold.txt`. Pass when the campaign aborts at start with the error.
- [ ] Lane 5. `ARENA_SLOW_TESTS=1 uv run pytest tests/test_lean_session.py tests/test_lean_session_warm.py`. Save `lean.txt`. Pass when the results match trunk except deleted fallback cases.
- [ ] Lane 6. Cold verification of `v9-sol-ski-01`'s best through `arena submit`. Save `cold.txt`. Pass when cold compiles still run on every version.
- [ ] Lane 7. `arena index build Core.InitsUpdatesComm` into a scratch cache. Save `index.txt`. Pass when the cold index build completes.
- [ ] Lane 8. `tests/test_lean_speed_gate.py` on an idle machine. Save `speed.txt`. Pass when it passes as at trunk.
- [ ] Lane 9. Fast suite and `npm test`. Save `fast.txt`. Pass when 0 failures.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when the `fallback` count drops and no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Warm compile p50 seconds and golden-session wall seconds.
- [ ] Probe. Ten warm compiles on one SKI proof and the golden session, at trunk and head, interleaved twice.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when the compile p50 is above 1.1 times trunk or the golden session above 1.2 times trunk.

**Review gate.** None. T11 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/11-one-lean-path` to the stack. The operator lands the stack.

## Move operator tooling out of the core into addons (T12, P0)

**Depends on.** T11.

**Files.**

- [ ] Delete the run-dir `state.json` writer `campaign.write_state` (7 call sites in campaign.py, plus cli/protocol.py, cli/run.py, seed.py, and the test patches) once `addons/dashboard` computes `best`, `leading_unverified` and `checking` itself from the ledger. Moved here from T01.
- [ ] Create `addons/README.md`, one line per addon, and a `[tool.uv.workspace]` member per addon so each has its own dependencies and entry point.
- [ ] Move to `addons/dashboard/` `arena/viewer_data.py`, `arena/cli/serve.py`, `arena/graph_viewer/`, `arena/plans.py`, `arena/cli/graph.py`, `arena/cli/live.py` and the `graph_state` code in `arena/campaign.py`. The campaign prints plain progress lines instead of a live board.
- [ ] Move to `addons/langfuse/` the Langfuse plugin install and patch from `packages/arena-pi/patches/`, the join, judge and preflight code of `arena/traces.py`, `arena/cli/preflight.py`, and the receipt gate at `arena/cli/campaigns.py:339`. The core gains one generic `--pi-extension PATH` option, repeatable, and passes it to Pi. The core keeps writing `trace-journal.jsonl`.
- [ ] Move to `addons/legacy-runs/` `arena/replay.py`, the `arena replay` body at `arena/cli/__init__.py:610-692`, `arena/summary.py`, `arena/cli/run_report.py`, a `require_schema` helper and one adapter per old era built from the T10 notes. The core writes a small `result.json` at run end with stop reason, spend, best and submission, and campaign tables read it.
- [ ] Move to `addons/lean-bench/` `arena/cli/lean_bench.py` and `arena/cli/lean_load.py` with their tests and the Lean runtime reports.
- [ ] Move to `addons/check/` `arena/cli/certify.py`, `check.py`, `smoke.py`, `evaluate.py`, `arena/tool_schema.py` and `arena/cli/text.py`. Tests that need `arena text budget` import the addon.
- [ ] Move to `addons/hybrids/` `arena/submit/recombine.py` and the `--previous` diff of `arena submit`. The core `arena submit` builds from one run per row.
- [ ] Create `tests/test_core_boundary.py`, which fails when any file under `arena/` or `packages/arena-pi/` imports or names `addons`, `langfuse`, `dashboard`, `viewer`, `legacy`, `replay` or `hybrid`.

**Build.**

- [ ] Move one addon per commit, code unchanged except imports, and make each addon's README name its entry point and the core API it reads.
- [ ] Add the boundary test last, so it proves the end state.

**You see.**

- [ ] `uv run --package arena-dashboard arena-dashboard runs/pi-budget/<run>` serves the run, and `uv run arena --help` lists no `serve`, `live`, `replay`, `preflight`, `lean-bench` or `text`.
- [ ] `arena run --pi-extension addons/langfuse/extension ...` traces to Langfuse, and a run without it traces nowhere and still writes its journal.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_core_boundary.py` passes, and fails when a probe import of `addons` is added to `arena/engine.py` on a scratch copy. Run `uv run pytest -q -p no:cacheprovider tests/test_core_boundary.py`.
- [ ] Each addon's moved tests pass from its folder. Run `uv run pytest -q -p no:cacheprovider addons`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Golden session at trunk and head with Langfuse loaded through `--pi-extension` at head. Save `golden.txt`. Pass when both give 9 of 9 and trace counts match.
- [ ] Lane 2. Golden session at head without the extension. Save `golden-plain.txt`. Pass when 9 of 9 pass, `trace-journal.jsonl` exists and no Langfuse call is made.
- [ ] Lane 3. Dashboard on the lane 1 run. Save `dashboard.txt`. Pass when the server answers its run, graph and spend endpoints.
- [ ] Lane 4. `addons/legacy-runs` summary of `v9-sol-ski-01`, `golf-sol-01` and `cm-ski-open-01`. Save `legacy.txt`. Pass when all three render through the adapters.
- [ ] Lane 5. Replay of `v9-sol-ski-01` through the addon. Save `replay.txt`. Pass when it reproduces trunk's replay output.
- [ ] Lane 6. Read `result.json` of the lane 1 run and compare with trunk's `summary.json`. Save `result.txt`. Pass when stop reason, spend and best match.
- [ ] Lane 7. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify without the Langfuse receipt.
- [ ] Lane 8. `rg -n "langfuse|viewer|dashboard|replay|legacy|hybrid" arena packages/arena-pi/extensions`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 9. Line counts of `arena/` and `packages/arena-pi/extensions` at trunk and head. Save `loc.txt`. Pass when the core shrinks by at least 8,000 lines.
- [ ] Lane 10. Fast suite, `npm test` and lint. Save `fast.txt`. Pass when 0 failures and no new lint findings.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. `arena --help` startup seconds, fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. Time each at trunk and head, interleaved twice.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when CLI startup is slower than trunk or either suite median is above 1.2 times trunk.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 3, lane 4 and lane 9 screenshots into `docs/history/media/T12-review-addons.txt`.
- [ ] Record a 30 to 60 second video of the dashboard addon and a Langfuse-on run start as `docs/history/media/T12-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/12-addons` to the stack. The operator lands the stack.

## Read the benchmark from one setting and check it on day one (T13, P0)

**Depends on.** T12.

**Files.**

- [ ] Add a required `benchmark` key under `[tool.arena]` in `pyproject.toml`. Edit `arena/engine.py:28`, `arena/cli/provision.py:38`, `arena/cli/run.py:652`, `arena/cli/doctor.py:79-84` and `arena/package.py:22` to read it through one function. No environment override exists.
- [ ] Create `arena/cli/bench_check.py`, registered as `arena bench check`. It reports per row whether the name, statement, positive `proof_length` and a heartbeat denominator exist in the fetched official data. It lists the distinct source, version and commit triples missing from `benchmark/derived/workspaces.tsv` with the disk each needs.
- [ ] Edit `arena/cli/provision.py` to provision `--primary` versions first and the rest with `--rest`.

**Build.**

- [ ] Replace the five literals with the one function in one commit, then add the check command, then primary-first provisioning.
- [ ] Nov 1 adds the hidden file and changes the key in one data-only commit, tagged in T24.

**You see.**

- [ ] `uv run arena bench check` prints one line per row and a missing-worktree table with a go or no-go disk line.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_bench_check.py` covers a row without a heartbeat, a duplicate name, a new version and a missing key. Run `uv run pytest -q -p no:cacheprovider tests/test_bench_check.py tests/test_engine.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Campaign dry run on two warm-up rows at trunk and head. Save `dry.txt`. Pass when both certify the same packets byte for byte.
- [ ] Lane 2. Build a 60-row file from the 15 warm-up rows under new names plus one row with no heartbeat, point the key at it in the export, and run `arena bench check`. Save `check.txt`. Pass when it flags exactly that row.
- [ ] Lane 3. With the 60-row key, `uv run arena provision --row <one renamed row> --primary` in plan mode. Save `provision.txt`. Pass when it resolves only the measurement version.
- [ ] Lane 4. With the 60-row key, a campaign dry run on two renamed rows. Save `dry-60.txt`. Pass when both certify.
- [ ] Lane 5. `rg -n "warmup.jsonl" arena`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 6. Remove the key from a copy of `pyproject.toml` and run `arena doctor`. Save `missing-key.txt`. Pass when it fails naming the key.
- [ ] Lane 7. `arena bench check` on the real warm-up file. Save `warmup-check.txt`. Pass when all 15 rows pass and no worktree is missing.
- [ ] Lane 8. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 9. Fast suite. Save `fast.txt`. Pass when 0 failures.
- [ ] Lane 10. Core rule counts at trunk and head. Save `core-rules.txt`. Pass when no count rises.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Wall seconds of `arena bench check` on 60 rows, and campaign dry-run seconds on two rows.
- [ ] Probe. Trunk has no check command, so time the dry run at trunk and head interleaved twice, and time the check at head three times.
- [ ] Baseline. Record the trunk dry-run time first.
- [ ] Rule. Head fails when the dry run is above 1.2 times trunk or the 60-row check takes more than 30 s.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 2 and lane 7 screenshots into `docs/history/media/T13-review-check.txt`.
- [ ] Record a 30 to 60 second video of `arena bench check` on the 60-row file as `docs/history/media/T13-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/13-benchmark` to the stack. The operator lands the stack.

## Run lanes on separate accounts through generic agent dirs (T14, P0)

**Depends on.** T13.

**Files.**

- [ ] Edit `arena/cli/run.py:941-946`, which seeds each run's Pi agent dir from `PI_CODING_AGENT_DIR`, to take a required `--agent-dir` that names the source dir directly. The core knows nothing about accounts.
- [ ] Edit `arena/cli/campaigns.py` to take `--lanes FILE`, a YAML list where each lane names its agent dir. Each lane runs its own rows in turn. A run that stops `usage_limit` ends as that, like any other stop reason.
- [ ] Edit `arena/cli/campaigns.py` to take `--resume RUN_ID...`, which resumes named same-schema runs through `open_run` on the given lanes.
- [ ] Move `arena/codex_limits.py` to `addons/accounts/` and create `addons/accounts/quota.py`, which sums each OpenCode Go account's list spend from current run ledgers with the 2x peak rule against its 5-hour, weekly and monthly limits.
- [ ] Create `addons/accounts/` commands `status`, `lanes`, which writes a lanes file from accounts with headroom, and `resume-stopped`, which lists runs that ended `usage_limit` and prints the `arena campaign --resume` command for the accounts with room. Account names and agent dirs live in ignored `accounts.yaml`, with `accounts.yaml.example` tracked.

**Build.**

- [ ] First prototype the open questions in Appendix A on the fake provider and record the answers in the trail. The questions are whether a resume under a different agent dir keeps one session and one ledger, and whether two OpenCode Go keys can run at once.
- [ ] Then the core options, then the addon.

**You see.**

- [ ] `uv run --package arena-accounts accounts status` prints each account, its kind, and its 5-hour, weekly and monthly use, with no secret.
- [ ] A campaign dry run with a lanes file prints the lane-to-agent-dir table.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_campaign.py` gains cases for lanes and `--resume` of a stamped run. `addons/accounts/tests` covers quota math with peak hours and the lanes builder skipping an exhausted account. Run `uv run pytest -q -p no:cacheprovider tests/test_campaign.py addons/accounts`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Campaign dry run with one agent dir at trunk and a one-lane file at head. Save `dry-one.txt`. Pass when both certify the same runs.
- [ ] Lane 2. Campaign dry run with three lanes on two fake Codex and two fake OpenCode Go agent dirs. Save `dry-lanes.txt`. Pass when each lane shows its agent dirs.
- [ ] Lane 3. Fake-provider run that returns a usage-limit error at its fifth call. Save `limit.txt`. Pass when the run ends `usage_limit` and nothing in the core retries it.
- [ ] Lane 4. `accounts resume-stopped`, then the printed `arena campaign --resume` on the second agent dir. Save `resume.txt`. Pass when the same run id continues and its ledger spend is continuous and at or below 2.5.
- [ ] Lane 5. Read the resumed run's `run-config.json` and graph. Save `no-seed.txt`. Pass when no seed field exists and the graph continues from the same nodes.
- [ ] Lane 6. `accounts status` with the real accounts, read-only. Save `accounts.txt`. Pass when Codex use matches the Codex reader and no credential appears.
- [ ] Lane 7. Quota math on `v9-sol-ski-01`'s ledger with peak hours. Save `quota.txt`. Pass when the DeepSeek list spend matches the ledger to 0.01.
- [ ] Lane 8. Check that `accounts.yaml` is ignored and that no tracked file holds a token. Save `secrets.txt`. Pass when git ignores the file and the scan finds nothing.
- [ ] Lane 9. `rg -n "codex|opencode|account|quota" arena packages/arena-pi/extensions`. Save `grep.txt`. Pass when only provider names in config parsing match.
- [ ] Lane 10. Golden session, fast suite and `npm test`. Save `suites.txt`. Pass when all pass.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Seconds from a usage-limit stop to the resumed run's first model call, and campaign dry-run seconds.
- [ ] Probe. Time the dry run at trunk and head interleaved twice. Trunk has no resume across agent dirs, so time the lane 4 gap three times at head.
- [ ] Baseline. Record the trunk dry-run time first.
- [ ] Rule. Head fails when the dry run is above 1.2 times trunk or the resume gap exceeds 120 s.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 2, lane 4 and lane 6 screenshots into `docs/history/media/T14-review-accounts.txt`.
- [ ] Record a 30 to 60 second video of the lane 3 stop and the lane 4 resume as `docs/history/media/T14-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/14-lanes` to the stack. The operator lands the stack.

## Compile on the primary toolchain only during a run (T15, P0)

**Depends on.** T14.

**Files.**

- [ ] Edit `arena/lean_session.py` and `arena/campaign.py` so a run warms and compiles only the measurement pin, starts no background warm-ups on other pins and runs no island all-version checks. There is no flag, because this is the one behavior.
- [ ] Edit `arena/submit/gates.py:111-150` so the every-toolchain cold gate runs only at `arena submit` time and reports per row which versions passed. A row whose other versions are not provisioned is listed as unchecked, never passed.
- [ ] Delete the code and tests of the in-run all-version checks.

**Build.**

- [ ] Delete the in-run multi-pin paths first, then change the submit gate report.

**You see.**

- [ ] `uv run arena lean status` during a run shows one project entry for that run.
- [ ] `arena submit` prints a per-row line with every listed version and pass, fail or unchecked.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_lean_session.py` gains a case that no other pin is warmed. `tests/test_submit.py` gains a case for an unprovisioned version. Run `uv run pytest -q -p no:cacheprovider tests/test_lean_session.py tests/test_submit.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Golden session at trunk and head. Save `golden.txt`. Pass when both give 9 of 9.
- [ ] Lane 2. Fake-provider run on `Cslib.SKI.parallelReduction_diamond`, then `uv run arena lean status`. Save `pins.txt`. Pass when only the measurement pin is warm.
- [ ] Lane 3. Same run, sampling Lean RSS every 5 s. Save `rss.txt`. Pass when the peak is below trunk's peak for the same run.
- [ ] Lane 4. `arena submit` on `v9-sol-ski-01` and `v9-sol-ccs-01`. Save `submit.txt`. Pass when every listed version is checked and reported.
- [ ] Lane 5. `arena submit` with one version folder renamed away. Save `missing-version.txt`. Pass when the row is reported unchecked on that version.
- [ ] Lane 6. `uv run arena provision --row Core.InitsUpdatesComm --primary` in plan mode. Save `provision.txt`. Pass when it plans only the measurement version.
- [ ] Lane 7. `rg -n "all_versions|other pins|background warm" arena`. Save `grep.txt`. Pass when only the submit gate matches.
- [ ] Lane 8. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 9. `tests/test_lean_speed_gate.py` on an idle machine. Save `speed.txt`. Pass when it passes.
- [ ] Lane 10. Fast suite and `npm test`. Save `fast.txt`. Pass when 0 failures.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Peak Lean RSS and median compile seconds during the lane 2 run.
- [ ] Probe. The same fake session at trunk and head, interleaved twice, sampling RSS every 5 s.
- [ ] Baseline. Record the trunk peak RSS and median compile seconds first.
- [ ] Rule. Head fails when peak RSS is not at least 20 percent below trunk or the median compile time is above 1.1 times trunk.

**Review gate.** None. T15 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/15-primary-only` to the stack. The operator lands the stack.

## Build the submission from one run per row (T16, P0)

**Depends on.** T15.

**Files.**

- [ ] Edit `arena/submit/` so `arena submit` picks the best cold-verified candidate of one named run per row and refuses two runs for the same row. Hybrids live in `addons/hybrids` since T12.
- [ ] Edit `arena/submit/__init__.py:138-151` and `arena/package.py:122-146` to take a required `--commit` for the archive and refuse a dirty or workspace-merge commit.
- [ ] Edit `arena/package.py:62-84` so the archive points at the top-level `README.md`, and delete the stale `package.report()` at `:230-290` with its test.
- [ ] Edit `arena/submit/ledger.py:104-108` so provenance records each call's provider and lane agent-dir name, never a credential.
- [ ] Create `arena submit budget-table`, which writes per-problem total, mean and maximum and the full table as LaTeX and Markdown from `provenance.json`.

**Build.**

- [ ] One commit per item.

**You see.**

- [ ] `arena submit --name t16 --runs <runs> --archive --commit v9` writes `code.tar.gz` and a provenance file with explicit providers.
- [ ] `arena submit budget-table --name t16` writes `budget.tex` and `budget.md`.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_submit.py` gains cases for two runs on one row being refused, a dirty commit refused and the budget totals. Run `uv run pytest -q -p no:cacheprovider tests/test_submit.py tests/test_package.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. `arena submit --no-hybrids` at trunk and `arena submit` at head on the five v9 full runs. Save `submit.txt`. Pass when both select the same candidates and proofs.
- [ ] Lane 2. Head with two runs for one row. Save `refuse-two.txt`. Pass when it refuses naming the row.
- [ ] Lane 3. `--archive --commit <workspace merge commit>`. Save `refuse-commit.txt`. Pass when it refuses with a clear message.
- [ ] Lane 4. `--archive --commit v9`, unpack into an empty folder and list it. Save `archive.txt`. Pass when the top level has `README.md` and no `vendor/`, `.scratch/` or `runs/`.
- [ ] Lane 5. Read `provenance.json`. Save `provenance.txt`. Pass when every row lists every call's provider and lane and the per-row spend sums the ledgers.
- [ ] Lane 6. `arena submit budget-table`. Save `budget.txt`. Pass when total, mean and maximum match a hand sum and the maximum is at or below 3.
- [ ] Lane 7. Scan `runs/submission/t16` for token-shaped strings and `auth.json`. Save `secrets.txt`. Pass when there are 0 hits.
- [ ] Lane 8. Validate `proofs.jsonl` names against the benchmark and the 8 MB limit. Save `proofs.txt`. Pass when every name matches and the size is far below the limit.
- [ ] Lane 9. `addons/hybrids` on two runs of one row. Save `hybrids.txt`. Pass when it still builds hybrids outside the core.
- [ ] Lane 10. Golden session, fast suite and `npm test`. Save `suites.txt`. Pass when all pass.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Wall seconds of `arena submit` on the five v9 runs.
- [ ] Probe. Trunk with `--no-hybrids` and head, interleaved twice.
- [ ] Baseline. Record the trunk value first.
- [ ] Rule. Head fails when its median is above 1.2 times trunk.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 4, lane 5 and lane 6 screenshots into `docs/history/media/T16-review-submit.txt`.
- [ ] Record a 30 to 60 second video of `arena submit` and `budget-table` as `docs/history/media/T16-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/16-submit` to the stack. The operator lands the stack.

## Rehearse the mega-run on the 15 warm-up rows (T17, P0)

**Depends on.** T16, and the operator's go for quota spend.

**Files.**

- [ ] Edit no tracked file. Write only under `runs/pi-budget/reh1-*` and `runs/submission/reh1`.

**Build.**

- [ ] Close the desktop apps or reboot so swap is empty, and record `free -g` and `df -h`.
- [ ] Build the lanes file with `accounts lanes` for three lanes on two Codex and two OpenCode Go accounts.
- [ ] Launch detached, never owned by a Claude shell. `setsid nohup uv run arena campaign --prefix reh1 --rows <15 names> --profile subscription --lanes runs/reh1-lanes.yaml --replicates 1 --plain > runs/pi-budget/reh1.console.log 2>&1 &`. The cap is the single $2.5 from `models.yaml`.
- [ ] Midway, stop one lane's run by PID and resume it with `arena campaign --resume` as the kill drill. Resume any `usage_limit` rows with `accounts resume-stopped`.
- [ ] At the end, `arena submit --name reh1 --runs <15 run ids> --archive --commit <head>`, unpack the archive in an empty folder and follow the README to `arena campaign --dry-run`.

**You see.**

- [ ] The campaign report lists 15 rows with a cold-verified candidate or a recorded reason.
- [ ] `accounts status` before and after shows the quota each account used.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The fast suite passes at the rehearsal commit before launch. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Compare each rehearsal row with the same row in `runs/pi-budget/v9-submission-b`. Save `scores.txt`. Pass when the mean is within 2 points of 90.89, noting that some baseline rows came from seeded or older runs.
- [ ] Lane 2. Sample `free -g` every 60 s for the whole campaign. Save `memory.txt`. Pass when MemAvailable never drops below 3 GB and no process is OOM-killed.
- [ ] Lane 3. Read every run's `result.json`. Save `stops.txt`. Pass when every run ends `limit_reached`, `usage_limit` or a recorded error, and no Lean pid lingers.
- [ ] Lane 4. Read the kill-drill run's ledger and graph. Save `resume.txt`. Pass when spend is continuous, the total is at or below 2.5 and the graph continues.
- [ ] Lane 5. Read `accounts status` deltas and the ledgers. Save `quota.txt`. Pass when no account passed its 5-hour limit and per-run Codex use is recorded for Appendix C.
- [ ] Lane 6. Per-run wall minutes and compile p50 and p95 from the ledgers. Save `timing.txt`. Pass when the mean is at or below 80 minutes at 3 lanes.
- [ ] Lane 7. `arena submit` gates. Save `submit.txt`. Pass when all 15 rows pass statement, forbidden, cold-compile and every-version gates or carry a recorded reason.
- [ ] Lane 8. Archive walkthrough in an empty folder. Save `walkthrough.txt`. Pass when every README command up to the dry run exits 0.
- [ ] Lane 9. Upload `proofs.jsonl` to the warm-up board only on the operator's go, and read the per-row result. Save `official.txt`. Pass when official scores match the local proxy within 0.5 per row.
- [ ] Lane 10. Scan every session log for model ids. Save `models.txt`. Pass when only `gpt-6.1-sol` and `deepseek-v4.1-flash` appear.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Campaign wall hours for 15 rows at 3 lanes, and rows per hour.
- [ ] Probe. The campaign's start and end stamps, plus per-run minutes from the ledgers. Trunk has no 3-lane team record, so the comparison is the single-lane v9 runs.
- [ ] Baseline. Record the single-lane v9 mean of 64 minutes per run first.
- [ ] Rule. The rehearsal fails when it delivers fewer than 2.2 rows per hour, because 60 rows must fit in about 28 hours of run time.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 1, lane 2, lane 6 and lane 7 screenshots into `docs/history/media/T17-review-rehearsal.txt`.
- [ ] Record a 30 to 60 second video of the campaign report and the archive walkthrough as `docs/history/media/T17-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] No code merges. The root records the verdict and files each defect found as a fix ticket on top of the stack.

## Trial code mode in the settled harness (T18, P1)

**Depends on.** T17, and the operator's go for quota spend.

**Files.**

- [ ] Edit no tracked file. Write only under `runs/pi-budget/cm2-*`.

**Build.**

- [ ] Run the three rows the rehearsal scored lowest, each twice from scratch at $2.5, once with `--code-mode all` and once without, alternating order. `--code-open` joins only if the operator confirms it, because it mounts the host read-write.
- [ ] Decide the mega-run setting from the result and record it in the trail.

**You see.**

- [ ] A table of the six runs with score, tokens, heartbeats and spend.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_code_mode.py` passes at the trial commit. Run `uv run pytest -q -p no:cacheprovider tests/test_code_mode.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Compare each code-mode run with its paired plain run. Save `pairs.txt`. Pass when the table exists for all three pairs.
- [ ] Lane 2. Count `run` tool calls and inner calls per actor. Save `usage.txt`. Pass when the counts are recorded per run.
- [ ] Lane 3. Count new-best credits per actor. Save `credits.txt`. Pass when credits are recorded per run.
- [ ] Lane 4. Read every run's `result.json`. Save `stops.txt`. Pass when every run ended `limit_reached` or with a recorded error.
- [ ] Lane 5. Scan code-mode sessions for file writes outside the run overlay. Save `sandbox.txt`. Pass when there are none.
- [ ] Lane 6. Read the ledgers. Save `spend.txt`. Pass when each run is at or below 2.5.
- [ ] Lane 7. Cold-verify each run's best through `arena submit`. Save `cold.txt`. Pass when each best compiles on every listed version.
- [ ] Lane 8. Peak memory per pair. Save `memory.txt`. Pass when code mode adds less than 2 GB.
- [ ] Lane 9. Wall minutes per pair. Save `timing.txt`. Pass when code mode adds less than 15 percent.
- [ ] Lane 10. Write the verdict line into `docs/history/RESULTS-v9-flags.md`. Save `verdict.txt`. Pass when the line cites all six runs.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Mean score difference, code mode minus plain, over the three pairs.
- [ ] Probe. The six runs in alternating order from the same commit.
- [ ] Baseline. Record the three plain scores first.
- [ ] Rule. Code mode joins the mega-run only when it wins at least two of three pairs and the mean difference is positive.

**Review gate.** None. T18 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] No code merges. The mega-run command in T24 includes `--code-mode all` only when the rule passed.

## Split tools.py into one module per tool (T19, P2)

**Depends on.** T18.

**Files.**

- [ ] Delete `arena/tools.py` and create `arena/tools/__init__.py`, one module per tool (`compile`, `goal`, `search`, `read`, `scratch`, `card`) and `arena/tools/common.py` for the 21 shared definitions.
- [ ] Edit importers found by `rg -n "from arena.tools import|arena\.tools\." arena tests addons packages`.

**Build.**

- [ ] Move code without changing it, one tool per commit.

**You see.**

- [ ] `wc -l arena/tools/*.py` shows no file above 700 lines.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The tool tests pass unchanged. Run `uv run pytest -q -p no:cacheprovider tests/test_tools_compile.py tests/test_tools_read_goal_search.py tests/test_tools_reply.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when the counts are equal and head has 0 failures.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `npm test`. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Replay `tests/fixtures/proof_tool_replay.json` through the protocol at trunk and head. Save `replay.txt`. Pass when every reply is byte-identical.
- [ ] Lane 6. `git diff --stat -M` of the ticket. Save `moves.txt`. Pass when git detects the moves and changed lines stay below 150.
- [ ] Lane 7. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify.
- [ ] Lane 9. `arena protocol` smoke on each tool with the fake provider. Save `protocol.txt`. Pass when every tool answers.
- [ ] Lane 10. `python -X importtime -c "import arena.tools"` at trunk and head. Save `import.txt`. Pass when head is not slower by more than 20 percent.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T19 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/19-tools-package` only if it is green by Oct 31 12:00 IST. The operator lands the stack.

## Extract three parts of campaign.py (T20, P2)

**Depends on.** T19.

**Files.**

- [ ] Create `arena/sources.py`, `arena/background.py` and `arena/finalize.py` from the source resolution, background jobs and cold-verify and submission sections of `arena/campaign.py`, after re-reading the line ranges at the ticket's base.
- [ ] Edit importers and the function-level imports in `campaign.py` that the moves touch.

**Build.**

- [ ] One move per commit, code unchanged, then one commit that turns lazy imports into module imports where the move broke the cycle.

**You see.**

- [ ] `wc -l arena/campaign.py` is below 3,000.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The run, background-check and submission tests pass unchanged. Run `uv run pytest -q -p no:cacheprovider tests/test_run_background_checks.py tests/test_stop_submission.py tests/test_runner.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when the counts are equal and head has 0 failures.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `ARENA_SLOW_TESTS=1 uv run pytest tests/test_runner.py`. Save `runner.txt`. Pass when the result matches trunk.
- [ ] Lane 5. `git diff --stat -M`. Save `moves.txt`. Pass when the moves are detected and changed lines stay below 200.
- [ ] Lane 6. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 7. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify byte for byte as at trunk.
- [ ] Lane 8. `arena submit` on two v9 runs. Save `submit.txt`. Pass when the output matches trunk.
- [ ] Lane 9. Import-cycle size with the B inventory's AST script at trunk and head. Save `cycle.txt`. Pass when the cycle is not larger.
- [ ] Lane 10. `npm test`. Save `ts.txt`. Pass when 0 failures.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite wall seconds and golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk values first.
- [ ] Rule. Head fails when either median is above 1.2 times trunk.

**Review gate.** None. T20 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/20-campaign-extract` only if it is green by Oct 31 12:00 IST. The operator lands the stack.

## Extract the Lean service from lean_session.py (T21, P2)

**Depends on.** T20.

**Files.**

- [ ] Create `arena/lean_service.py` from the service section of `arena/lean_session.py`, after re-reading the range at the ticket's base, and move every caller of `python -m arena.lean_session serve` to `python -m arena.lean_service` in the same commit.

**Build.**

- [ ] One move commit with all callers, code unchanged.

**You see.**

- [ ] `uv run arena lean status` and `uv run arena lean stop` work as before.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The Lean session tests pass unchanged. Run `uv run pytest -q -p no:cacheprovider tests/test_lean_session.py tests/test_lean_session_warm.py tests/test_lean_health.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. `ARENA_SLOW_TESTS=1 uv run pytest tests/test_lean_session.py` at trunk and head. Save `lean.txt`. Pass when both pass.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. Start the service, compile one proof, `arena lean status`, `arena lean stop`. Save `service.txt`. Pass when each step succeeds and no pid remains.
- [ ] Lane 4. `tests/test_lean_speed_gate.py` on an idle machine. Save `speed.txt`. Pass when it passes.
- [ ] Lane 5. `git diff --stat -M`. Save `moves.txt`. Pass when the move is detected.
- [ ] Lane 6. `rg -n "lean_session serve" arena addons packages tests`. Save `grep.txt`. Pass when there are 0 hits.
- [ ] Lane 7. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 8. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify.
- [ ] Lane 9. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 10. Fast suite and `npm test`. Save `fast.txt`. Pass when 0 failures.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Warm compile p50 seconds on one SKI proof.
- [ ] Probe. Ten warm compiles at trunk and head, interleaved.
- [ ] Baseline. Record the trunk p50 first.
- [ ] Rule. Head fails when its p50 is above 1.1 times trunk.

**Review gate.** None. T21 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/21-lean-service` only if it is green by Oct 31 12:00 IST. The operator lands the stack.

## Merge duplicated file helpers into one module (T22, P2)

**Depends on.** T21.

**Files.**

- [ ] Create `arena/io.py` with `read_jsonl`, `write_atomic` and `locked`.
- [ ] Edit the 11 JSONL readers, 10 temp-and-replace writers and 25 raw `flock` sites listed in section 5 of the B inventory, and the 14 `ROOT = Path(__file__)` lines.

**Build.**

- [ ] Use a codemod script kept in the trail, one helper per commit.

**You see.**

- [ ] `rg -c "os.replace|fcntl.flock" arena` matches only `arena/io.py`.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_io.py` covers a torn write and a concurrent append. Run `uv run pytest -q -p no:cacheprovider tests/test_io.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at trunk and head. Save `fast.txt`. Pass when head has 0 failures.
- [ ] Lane 2. Golden session. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow. Save `slow.txt`. Pass when the result matches trunk.
- [ ] Lane 4. `ARENA_SLOW_TESTS=1 uv run pytest tests/test_scheduler_slow.py tests/test_campaign_handoff_slow.py`. Save `concurrency.txt`. Pass when both pass.
- [ ] Lane 5. Kill a fake run mid-write by PID and resume it. Save `crash.txt`. Pass when every state file parses.
- [ ] Lane 6. Lint and type check. Save `lint.txt`. Pass when there are no new findings.
- [ ] Lane 7. Campaign dry run on two rows. Save `dry.txt`. Pass when both certify.
- [ ] Lane 8. Dashboard addon on the lane 2 run. Save `dashboard.txt`. Pass when it renders.
- [ ] Lane 9. `rg -n "fcntl|os.replace" arena`. Save `grep.txt`. Pass when only `arena/io.py` matches.
- [ ] Lane 10. `npm test`. Save `ts.txt`. Pass when 0 failures.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Golden-session wall seconds.
- [ ] Probe. `/usr/bin/time -f %e` on the golden session, run trunk, head, trunk, head.
- [ ] Baseline. Record the trunk value first.
- [ ] Rule. Head fails when its median is above 1.1 times trunk.

**Review gate.** None. T22 is not review-gated.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/22-io-helpers` only if it is green by Oct 31 12:00 IST. The operator lands the stack.

## Write the documentation set and the top-level README (T23, P0)

**Depends on.** T16 for content. Drafting starts after T07.

**Files.**

- [ ] Create `README.md` with what the harness does, requirements outside the repo, `uv sync`, `arena fetch-official`, `arena provision`, `arena bench check`, the one campaign command, `arena submit`, the two profiles, the budget rule, expected time, and a pointer to `addons/README.md`.
- [ ] Create `.env.example` with variable names only.
- [ ] Create `docs/tutorial/first-run.md`.
- [ ] Create `docs/how-to/run-a-campaign.md`, `build-the-submission.md`, `add-a-model.md`, `add-a-hidden-benchmark.md`, `run-on-several-accounts.md` and `edit-agent-text.md`.
- [ ] Create `docs/reference/cli.md` generated from `arena --help`, `config.md`, `agent-text-layout.md`, `scoring.md`, `run-directory.md` with the schema stamp, and `tool-surface.md`.
- [ ] Create `docs/explanation/architecture.md` with the core and addon boundary, `team-design.md`, `budget-rule.md`, `design-rules.md` with the five rules of this plan, `lean-runtime.md` and `results-history.md`.
- [ ] Create one README per addon with its entry point, the core API it reads and an example.
- [ ] Fold `docs/SUBMISSION-checklist.md` into `build-the-submission.md` and move the old file to `docs/history/`.

**Build.**

- [ ] Write under the technical-writing skill in full, then unslop. One Diataxis mode per file.
- [ ] Generate `cli.md` with a script so it is rebuilt after any option change.
- [ ] The results history covers v3 84.41 rank 4, v7 88.45 rank 7, v8e 90.63 rank 6 and v9-submission-b 90.89 local, with the negative results, from the owner memory notes.

**You see.**

- [ ] A new reader can follow `README.md` from an empty folder to `arena campaign --dry-run`.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] `tests/test_docs.py` checks that every command in `README.md` and `docs/how-to/*.md` code blocks names an existing `arena` subcommand or addon entry point and option. Run `uv run pytest -q -p no:cacheprovider tests/test_docs.py`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Trunk has no top-level README, so gate the end state. Follow `README.md` in an empty export to `arena campaign --dry-run`. Save `readme.txt`. Pass when every command exits 0.
- [ ] Lane 2. Follow `docs/tutorial/first-run.md` on the fake provider. Save `tutorial.txt`. Pass when every step works.
- [ ] Lane 3. Follow `docs/how-to/add-a-hidden-benchmark.md` with the 60-row file. Save `hidden.txt`. Pass when `arena bench check` and a dry run succeed.
- [ ] Lane 4. Follow `docs/how-to/build-the-submission.md` on two v9 runs. Save `submit.txt`. Pass when the archive and budget table appear.
- [ ] Lane 5. Regenerate `docs/reference/cli.md` and diff. Save `cli.txt`. Pass when there is no diff.
- [ ] Lane 6. Link check across `README.md`, `docs/` and `addons/`. Save `links.txt`. Pass when every link resolves.
- [ ] Lane 7. Scan prose for long dashes, curly quotes and the unslop banned list. Save `style.txt`. Pass when there are 0 hits outside `docs/history/`.
- [ ] Lane 8. `rg -n "hrushikesh|/mnt/SharedDrive|leaderboard key" README.md docs addons --glob '!docs/history/**'`. Save `pii.txt`. Pass when there are 0 hits.
- [ ] Lane 9. A cold reader lane reads only `README.md` and `docs/explanation/architecture.md` and answers five fixed questions about the run path and the addon boundary. Save `cold-reader.txt`. Pass when all five answers are right.
- [ ] Lane 10. Compare `docs/explanation/budget-rule.md` and `design-rules.md` with the project `CLAUDE.md` learned rules and the memory notes. Save `rules.txt`. Pass when every rule appears and none contradicts code.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Minutes for a cold reader lane to reach `arena campaign --dry-run` from the README.
- [ ] Probe. Trunk has no README, so time the lane 1 walkthrough at head twice and set an absolute budget.
- [ ] Baseline. Record that trunk has no README and no walkthrough time.
- [ ] Rule. The README fails when the walkthrough takes more than 20 minutes excluding downloads, or needs a step it does not state.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 1 and lane 9 screenshots into `docs/history/media/T23-review-docs.txt`.
- [ ] Record a 30 to 60 second video scrolling `README.md` and the docs tree as `docs/history/media/T23-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The root appends `v10/23-docs` to the stack. The operator lands the stack.

## Freeze the code and tag the mega-run commit (T24, P0)

**Depends on.** The last ticket merged before Oct 31 20:00 IST.

**Files.**

- [ ] Edit no code. Tag the frozen code commit `mega-v10-code` on Oct 31 and push the tag.
- [ ] On Nov 1, add the hidden benchmark file and change the `benchmark` key in one data-only commit, and tag it `mega-v10`.

**Build.**

- [ ] Confirm `git status` is clean, so every mega-run `run-config.json` records `mega-v10` with `dirty: false`.
- [ ] Write the Nov 1 runbook into `docs/how-to/run-a-campaign.md` if T23 did not, from section 7 of the D inventory adjusted to the subscription profile, lanes and `accounts resume-stopped`.
- [ ] After the freeze allow only docs commits, and build the archive from the final docs commit with `git diff --stat mega-v10 <final>` attached to show docs-only changes.

**You see.**

- [ ] `git rev-parse mega-v10-code` equals `origin/main`, and `arena doctor` passes at the tag.

**Verify, unit.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] The fast suite passes at the tag. Run `uv run pytest -q -p no:cacheprovider`.

**Verify, live.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked. Ten lanes on the configured `swarm workers` model at the PR head, per the boot recipe.

- [ ] Lane 1. Regression lane against trunk. Fast suite at `v9` and at `mega-v10-code`. Save `fast.txt`. Pass when the tag has 0 failures.
- [ ] Lane 2. Golden session at the tag. Save `golden.txt`. Pass when 9 of 9 pass.
- [ ] Lane 3. `tests/test_runner.py` slow at the tag. Save `slow.txt`. Pass when it passes.
- [ ] Lane 4. `npm test` at the tag. Save `ts.txt`. Pass when 0 failures.
- [ ] Lane 5. Campaign dry run with the subscription profile and the real lanes file on all 15 warm-up rows. Save `dry15.txt`. Pass when all certify.
- [ ] Lane 6. `arena bench check` on the 60-row test file. Save `check60.txt`. Pass when only the planted bad row is flagged.
- [ ] Lane 7. `accounts status` with the real accounts. Save `accounts.txt`. Pass when every account has headroom for its share of 60 runs per Appendix C.
- [ ] Lane 8. `df -h /mnt/SharedDrive` and `free -g`. Save `machine.txt`. Pass when at least 150 GB is free and swap is empty.
- [ ] Lane 9. `tests/test_core_boundary.py` and line counts of the core and addons. Save `boundary.txt`. Pass when the boundary test passes and the counts are recorded for the report.
- [ ] Lane 10. Cold-reader walkthrough of the README at the tag. Save `readme.txt`. Pass when it reaches the dry run.

**Verify, perf.** Tests alone are not sufficient verification. A PR is verified only when its unit, live, and perf boxes are all checked.

- [ ] Metric. Fast-suite and golden-session wall seconds at `v9` and at `mega-v10-code`.
- [ ] Probe. `/usr/bin/time -f %e` on both commands, run trunk, head, trunk, head.
- [ ] Baseline. Record the `v9` values first.
- [ ] Rule. The tag fails when either median is above 1.2 times `v9`.

**Review gate.** The operator reviews before merge.

- [ ] Copy lane 5, lane 7 and lane 8 screenshots into `docs/history/media/T24-review-freeze.txt`.
- [ ] Record a 30 to 60 second video of the dry run and `accounts status` as `docs/history/media/T24-review.cast`.
- [ ] Post the screenshots and the video in chat. Stop at merge-ready. Wait for the operator's click.

**Merge.**

- [ ] Root's clean verdict at the exact head SHA.
- [ ] Bugbot triage done.
- [ ] Base and verdict are current under the execution playbook and the patch-id rule in `playbooks/shipping.md`.
- [ ] The operator lands the whole v10 stack into `main`, and the root tags `mega-v10-code` on the result.

## Close the program

- [ ] Every box above is checked with its evidence, or carries a `skip` reason for a P1 or P2 ticket cut at the freeze.
- [ ] Reply to the operator with the report the execution playbook names.
- [ ] Update the owner memory note `final-shape-decisions.md` with the tags, the cut tickets and the rehearsal numbers.

## Appendix A. Prototype evidence

No prototype ran before this plan. The evidence is five read-only inventories written on 2026-10-27, each with file and line citations.

- `~/.claude/orchestrate/final-shape/inventory/A-flags.md` covers flags, gated code and run usage from 213 `run-config.json` files.
- `~/.claude/orchestrate/final-shape/inventory/B-modules.md` covers the import graph, dead code from vulture, and split seams.
- `~/.claude/orchestrate/final-shape/inventory/C-layout.md` covers layout, experiments, docs, tests and agent-text.
- `~/.claude/orchestrate/final-shape/inventory/D-megarun.md` covers competition rules from the Space source, campaign mechanics, ingestion, routing and timing.
- `~/.claude/orchestrate/final-shape/inventory/E-fallbacks.md` covers every fallback, old-shape reader and defensive guard, the run-dir schema and the addon split, with 14 hazards and their single replacement paths.

One fact the plan relies on was read directly. `arena/cli/run.py:941-946` seeds each run's Pi agent dir, including `auth.json`, from `PI_CODING_AGENT_DIR`, so a lane's account is a lane's agent dir.

These stay unproven and are settled by the first box of the ticket named.

- Resuming one run dir under a different agent dir keeps the session and spend continuous. T14 prototype.
- Two OpenCode Go keys from different people can run at once from one machine without a provider block. T14 prototype.
- Ending a run on a Lean session failure instead of compiling cold costs fewer rows than it saves. T11 and T17.
- Primary-only runs keep zero-shot compatibility near today's 100 percent once other versions are checked at submit time. T15 and T17.
- Three lanes of Sol plus DeepSeek fit in 30 GB of RAM on this 4-core machine. T17.
- Sol on OpenRouter behaves like Sol on the Responses API. Only the reproduction profile depends on it, and no run checks it before the freeze unless the operator funds a short trial.

## Appendix B. Alternatives rejected

- Running the mega-run on OpenRouter. It is the compliant route, but the operator cannot fund about $150 up front, so it stays the reproduction profile only.
- A top-level `tools/` folder for operator tooling. Today's `tools/` holds experiment leftovers, and `addons/` says the pieces are optional and loaded on purpose.
- Moving `arena/` into `packages/arena/`. It is cosmetic and would churn every import and test path four days before the freeze.
- Keeping Langfuse detection in the core. The core instead passes any `--pi-extension` to Pi and knows no integration by name.
- Account logic in the core campaign. The core takes generic agent dirs and lanes, and `addons/accounts` owns quota and the resume of stopped rows.
- Deleting crash resume of the same run. It reads only same-schema runs, the cap is per run, and lane resume depends on it.
- Keeping cold compiles as a fallback when the Lean session fails. A silent cold path kept spending on slow compiles, so a failed session now ends the run with no spend or an inconclusive check.
- Environment overrides for numbers and the benchmark path. Each value has one home, so a run's behavior is readable from two files.
- Deleting code mode. The operator keeps it, and T18 measures it in the settled harness.
- Deleting OpenCode Go peak pricing. The mega-run bills through OpenCode Go, so peak billing affects quota.
- Seeding a continuation after a usage limit, as the v8d driver did. It breaks the from-scratch rule.
- Splitting `run_control.py`, `reply.py`, `context.py` and the core of `orchestration.py`. A 19-module import cycle ties them together, so a split adds lazy imports without reducing reader load.
- Refactoring after the mega-run. The archive must be the code that produced the proofs.
- Step 0 packet rules, the Vexorium floor-claim and fresh-auditor ideas, and spending the last $0.5 on strategies for later rows. The operator parked them until after the refactor. Each changes run behavior and needs its own A/B before the freeze, or waits until after the competition.
- Worktree lanes. The repo note `no-worktree-minions.md` records stray GitButler branches, so lanes export commits with `git archive`.

## Appendix C. Risks

- **Track rule.** The Space says every closed-track call must go through OpenRouter and direct provider APIs are not allowed. A mega-run on Codex and OpenCode Go, disclosed honestly in provenance as T16 requires, may be judged outside that rule. The operator accepted this on 2026-10-27. The reproduction profile from T06 is the mitigation, and an organizer question stays open. Lands in T06 and T16.
- **Codex quota.** By estimate from the v8d driver log, one Sol team run uses about 13 percent of a Codex 5-hour window and about 2 percent of the weekly limit. One account sustains about 1.5 lanes, and 60 runs need about 126 percent of one week, so three lanes need two Codex accounts. T14 measures it and T17 confirms it.
- **OpenCode Go quota.** DeepSeek's share is about $1 of list spend per run by estimate from `v9-sol-ski-01`. One key allows about $16 per 5 hours and $40 per week, and weekday peak hours bill double. Three lanes need both keys, and Nov 2 and Nov 3 are weekdays with peak hours. T14 tracks it.
- **Stricter Lean path.** Without cold fallback, a flaky Lean service ends runs instead of slowing them. T11 lane 2 and T17 measure how often that happens. The response is fixing the service, not restoring a fallback.
- **Disk.** The 15 warm-up rows use 66 GB of workspaces and 117 GB is free. Sixty rows may need 100 to 200 GB more by estimate. Primary-first provisioning from T13 and T15 lets runs start early, and T24 requires 150 GB free.
- **Provisioning time.** About 5 hours for 12 versions was measured. Sixty rows may need about 25 hours serial by guess. It overlaps with runs through primary-first ordering.
- **Machine.** A 4-core laptop with 30 GB RAM and full swap at idle. T17 measures three lanes, and the desktop is stripped before T17 and the mega-run.
- **Schedule.** Twenty-five tickets in four days. P2 tickets go first, then T18. T00 to T17, T23 and T24 are the floor. T10, T11 and T12 are the largest P0 tickets and get the strongest owners.
- **Addon drift.** An addon that reads run dirs breaks when the schema changes. Each addon checks the stamp through `require_schema`, and the dashboard and legacy readers have live lanes in T12.

## Appendix D. Links and reading list

- Read before editing. `docs/PLAN-cleanup-for-submission.md`, `agent-text/README.md`, `docs/history/SPEC-harness-v8.md` after T07, and the five inventories in Appendix A.
- Competition rules. `https://huggingface.co/spaces/delta-lab-ai/lean-refactor-arena`, quoted in section 1 of the D inventory.
- Owner rules. The project `CLAUDE.md` learned rules, and memory notes `final-shape-decisions.md`, `runs-from-scratch.md`, `no-mechanical-closers.md`, `token-gpu-poor.md`, `test-budget.md`, `launch-gate-golden-session.md`, `kill-by-pid-only.md`, `rm-explicit-paths.md`, `minion-models.md`, `no-worktree-minions.md`.
- The how skill applies to T10, T11, T12 and T14 before their owners start. The interrogate skill applies to T03, T10, T11, T12 and T14 before their verdict.
- The decision trail lives at `.audit/final-shape.tsv` per `skills/show-me-your-work/SKILL.md`.

## Status after the submission cleanup pass (2026-10-29, branch v10/40-submission-cleanup)

Checked against the stack v10/25..v10/40 and the tree.

- Done earlier on the stack: T01 to T05, T06 (two profiles, DeepSeek profile), T07 (experiments layout, `.scratch`, `tools/audits`, `replay3-report.txt`, `docs/H1.md` and the v5 to v8 docs gone from tracking; `.gitignore` deduped), T08 (vendor submodules replaced by `arena fetch-official`), T09, T10 to T14, T15, T16, T23 (README and docs set).
- Done in this pass: the ignored leftover folder `tools/audits/` is deleted; `tools/card_effect.py` moves to `experiments/strategy-bank/card_effect.py`, so no `tools/` folder remains. Every `arena/*.py` module has a live importer; fast suite 1071 passed.
- Left for owner: T00 (merge v9 to main), T17 (rehearsal run), T18 (code-mode trial), T24 (freeze and tag); T19 to T22 (optional P2 splits of `tools.py`, `campaign.py`, `lean_session.py` and the file helpers); the live and perf lanes of every ticket; the T14 usage-limit decision. `vendor/arena-space` stays: it feeds the scoring denominators. `experiments/opencode-v2/opencode-v2-p0.md` keeps one local path as part of its record.
