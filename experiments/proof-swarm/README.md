# proof-swarm

**Question.** Can external CLI agents, Gemini through `agy` and `grok-4.7` through `grok`, shorten our submission proofs in parallel, when the only way they can score a proof is one wrapper script?

**Setup.** Everything lives in this folder and resolves its root from its own location.

- `kit/try.py` is the only compile path an agent may use: `python3 kit/try.py <row dir> <lane D|R> <cand.lean> "<idea>"`. It rejects normalized duplicates of anything either lane tried (exit 3), caps each lane at 25 compiles (exit 5), runs `arena-check eval` under a flock in `/tmp/claude-1000/`, appends to `ledger.md`, `tried.jsonl` and `progress.jsonl`, and updates `best.lean` and `best.json` itself. Lane R also rejects redesigns that change less than 15% of the tokens against either best.lean or the original proof.lean (exit 4).
- `kit/diag.py <row dir> <file> <lane>` profiles a candidate with Lean tracing: the 8 costliest tactic steps, the goal count after each proof line, linter warnings and "Try this" hints, and a per-category "where it goes" split of the heartbeats. Profile heartbeats run about 29% high; use them only to rank steps. Only try.py gives the official count. `kit/heads/` holds each row's file head (everything before the theorem) so diag.py can rebuild the file.
- Two lanes per row. D = trim (small token and heartbeat edits). R = redesign (at least 15% of tokens changed).
- `kit/tok.py <row dir> <cand> [hb]` counts tokens with the official counter (`arena.engine._proof_length`), prints tokens per proof line and the estimated score at the given heartbeats, without Lean. Agents use it before compiling.
- `kit/add_row.py <key> <row> <submission.jsonl>` adds a row: `rows/<key>/` with proof.lean and best.lean from a submission, the diag head file (marker placed before the theorem's doc comment and after any module doc) and its `kit/meta.json` entry. diag.py reads its rows from meta.json.
- `kit/gen_prompts.py` fills the prompt template from `kit/meta.json` (row name, workspace, source file, score exchange rates) and writes `rows/<row>/PROMPT-D.md` and `PROMPT-R.md` with absolute paths under this folder. Rerun it after moving the repo.
- `rows/<row>/` holds the live state of each row (swarm4: fiber, fund, fsub, inter; 2026-10-29 evening: ski, inits, ccs, extold, em, wick): prompts, `proof.lean` (the baseline, taken from v10-submission-a), `best.lean`, `best.json`, ledgers, `prior.md` (earlier notes), `row.txt` (the arena row id) and a `.grok/config.toml` that disables the Notion MCP for that agent. Candidates, result jsons, `.err` files and locks were not copied.
- Sandboxing. agy runs as `agy --model gemini-3.8-flash-medium --sandbox --dangerously-skip-permissions --output-format json --print-timeout 60m -p "$(cat PROMPT)"` from the row directory. grok runs as `grok -m grok-4.7 --reasoning-effort medium --sandbox leanswarm <permission rules> --no-subagents --disable-web-search --output-format json --prompt-file PROMPT` with `GROK_HOME=/mnt/SharedDrive/Ubuntu-SymLinks/.grok`, because grok refuses to sandbox through the `~/.grok` symlink. The `leanswarm` profile (workspace writes plus the uv cache, `.venv`, `workspaces/`, `/run/user/1000` and `runs/evaluations`) is in `kit/grok-sandbox.toml`; append it to `~/.grok/sandbox.toml` once.
- grok read and exec limits are enforced by permission rules built in `kit/launch-pick.sh` (no `--always-approve`): Bash only for try.py, diag.py and tok.py; writes only in the agent's row; reads denied for the kit, other rows, history, notes and harness code. Verified with a probe agent: reading try.py by file tool or `head` is refused. agy has no such rules; its limits are prompt-only.
- agy usage notes (flags, quotas, the headless permission problem) are in `notes/agy.md`.

**Result.** Best proof per swarm. Before and after are row proxy scores (tokens, heartbeats). Sources: `history/swarmN/<row>/best.json` and the changed-row table in `runs/pi-budget/v10-submission-a/MANIFEST.md`.

| Swarm | Agents | Rows | Best before -> after | Source |
|---|---|---|---|---|
| breakthrough | claude-opus by hand, diagnostics, warning and format probes | SKI, EM, Wick, CCS, core | SKI 80.84 -> 81.11 (133 -> 130 tok, 343 -> 342 hb) | `history/breakthrough/ski/opus-best.lean` |
| swarm | 4 agy agents, free-form prompt | em, wick, subst, ccs | subst 88.70 -> 88.82 (39 -> 43 tok, 1110 -> 1025 hb); ccs unchanged (best = proof); em and wick unscored here | `history/swarm/*/best.lean` |
| swarm2 | agy, lane D with try.py | em, wick | em 84.99 -> 86.99 (360 -> 287 tok, 5070 -> 4885 hb); wick 84.93 -> 85.14 (321 tok, 7687 hb) | `history/swarm2/*/best.json` |
| swarm3 | agy, lane D with diag.py added | em, wick | no gain over swarm2 (same best.json) | `history/swarm3/*/best.json` |
| swarm4 | grok-4.7 (agy quota was gone) | fiber, fund, fsub, inter | no gain; the fund D agent made 15 compiles; fiber D/R were still running when this snapshot was taken | `rows/*/best.json` |

| 2026-10-29 evening | grok fund R + fiber D (tok.py, attack order, enforced reads); agy waves on ski, inits, ccs, extold (D then R, ski first on claude-opus via agy until its quota ran out after 11 min) | fund, fiber, ski, inits, ccs, extold | no gain on any row; trims tie or lose to heartbeats, closer-based cuts (`grind`, `aesop`) cost thousands of hb | `rows/*/ledger.md` |
| `fresh/ski1` | 4 agy + 4 grok from scratch, 4 directions, per-CLI shared ideas log | ski | bare-agent ceiling 67.04 (agy) vs 81.11; see `fresh/ski1/FINDINGS.md` | `fresh/ski1/` |

The fifth changed row in v10-submission-a, `fundamental_theorem_of_variational_calculus'` (91.42 -> 91.57, 119 -> 112 tok, 1448 hb), came from a route-variation attempt (source "swarm route-var B"), not from these folders; it is the baseline of the swarm4 fund row.

v10-submission-a projects a mean of **91.07** against **90.89** for v9-submission-b, with 5 changed rows (SKI, EM, Wick, subst, fund; full-mode eval passed on every listed toolchain, evals in `history/v10eval/`). It was not produced by a paid arena run and was not uploaded. `kit/build_submission.py` builds the 4 history-backed rows into a copy of v9-submission-b (the fund row was added by hand); `kit/gate.py` runs the static gate over the result.

**Lessons.**
- agy quota ran out on 2026-10-29 after 8 agents ran for about 10 minutes. Gemini runs are quota-bound, not time-bound; start no more than 4 agents.
- In the first swarm4 attempt the agents only ran diag.py and never compiled. The prompt now has a "Lessons" style rule set (read ledger and progress first, compile one candidate at a time, STUCK instructions) and says that diag.py is not a score.
- grok-4.7 alone on fund lane D: 15 compiles, no gain, about $1.99. Small trims on an already golfed proof do not pay for themselves.
- diag.py on fund L11 showed 846 profile heartbeats: unification 430, reduction 194, instance 122, elaboration 100. That split shows where a redesign has to cut; trims cannot touch it.
- Points per token differ about 10x between rows (exchange rates in meta.json): fiber and fund pay 0.02-0.04 per token, inits, ccs and extold 0.13-0.15, and SKI pays 2.41 per 100 hb. Pick rows by rate, not by gap.
- Explicit arguments, ascriptions and `let` move unification cost into elaboration rather than removing it (fund L11 430 -> 274 unification, total flat; EM `.const_mul` constants +20 to +40 hb).
- A heavy `simp only` can be profiled lemma by lemma by splitting it into single-lemma calls. On EM the cost is the three `*_apply` lemmas forced by taking the time derivative as a linear map applied to 1, not the lemma choice.
- agy agents ignore prompt-only rules (one ran diag.py 23 times against "at most 3") and quit before their compile cap.
- Wrapping compile in one script (dedupe, cap, ledger, best) kept the lanes honest and the logs complete.

**Verdict.** Parallel external agents gave small gains on rows with slack (EM +2.0, Wick +0.2, subst +0.1) when the compile path was constrained, and nothing on rows that were already golfed (swarm3, swarm4). The gain is below the cost in quota or money on rows above about 91. Not adopted into the harness; the kit stays here for reuse.

**How to run.** From the repo root, with Lean workspaces in `workspaces/`:

- Regenerate prompts: `python3 experiments/proof-swarm/kit/gen_prompts.py`
- agy, 8 agents: `bash experiments/proof-swarm/kit/launch-agy.sh`
- grok, 8 agents: `bash experiments/proof-swarm/kit/launch-grok.sh medium`
- grok, chosen agents: `bash experiments/proof-swarm/kit/launch-pick.sh medium "fund R" "fiber D"`
- agy, chosen agents: `bash experiments/proof-swarm/kit/launch-agy-pick.sh "ski R claude-opus-4-6-thinking" "inits D"` (model optional, default gemini-3.8-flash-medium)
- From-scratch swarm (4 agy + 4 grok on one row): `uv run --no-sync python experiments/proof-swarm/fresh/setup.py <key> <run>`, then `bash experiments/proof-swarm/fresh/launch.sh <run>`; stop with `fresh/stop.sh <run>`. A row dir's `shared.json` sets the ideas log path and the compile cap read by try.py.
- Watch: `watch -n 30 bash experiments/proof-swarm/kit/progress.sh`
- Stop (by recorded PIDs): `bash experiments/proof-swarm/kit/stop.sh`
- Re-evaluate every row's best.lean: `bash experiments/proof-swarm/kit/collect.sh`

**Layout.** `fresh/` (from-scratch swarm setup and the ski1 run), `notes/` (breakthrough notes: agy, leaderboard gap, Lean diagnostics, tokens, warnings; `an.py` and `ct.py` analysis scripts), `kit/`, `rows/`, `history/` (swarm, swarm2, swarm3, breakthrough, v10eval).

**History notes.**
- Copied on 2026-10-29 from a volatile `/tmp/claude-1000/.../126c93e6-.../scratchpad`; absolute scratchpad paths in scripts and prompts were rewritten to this folder. Historical swarm prompts now point at `kit/try.py` and `kit/diag.py` (the latest versions, not the ones they ran with) and their candidate files were not kept.
- Not copied: `breakthrough/diag/` (16 MB of traces), all `cand-*.lean` and `result-*.json` of swarms 1-4, `.err` files, `pids.txt`, `streak.json`, `__pycache__`, `fundtmp/`, `swarm/probe*`, the swarm 1 launch scripts, and `swarm4/fund` and `swarm4/fiber` live outputs after the snapshot. No file above 512 KB was found in the breakthrough row dirs.
