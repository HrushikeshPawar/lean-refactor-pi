# Facts for the competition report (single source for section writers)

Every number here was read from the repo, run files or session transcripts on 2026-11-04. Section writers cite these numbers and the named files; they verify anything they add against the repo before writing it. Transcript ids are internal and never go in the paper.

## Competition and rules
- Lean Refactor Arena, NeurIPS 2026 VeriCode workshop competition (Space: huggingface.co/spaces/delta-lab-ai/lean-refactor-arena). Two tracks: closed (API models, US$3 per problem at list prices) and open (4xA100, 48 h). We entered the closed track only.
- Benchmark: 60 final problems from Strata, PhysLib, CSLib, ArkLib, PutnamBench and LeanPool (13 of them were also in the 15-problem warm-up set). File `benchmark/original/full.jsonl`, sha256 pinned in `benchmark/SHA256SUMS`.
- Proofs and code due Nov 3 2026 AoE; report due Nov 8 AoE on OpenReview. Report: 4-9 pages (template says at least 3) excl. references and appendices; four required sections in order: Approach, Models, Budget accounting, Reproduction. Not anonymized. Reviewers (chair + Lean repo maintainers) check the result is real, honestly accounted for, within budget, reproducible from the code archive. Novelty is not scored.
- Score per row = mean of three axes: token reduction % (1 - tokens/ref_tokens), heartbeat reduction % (1 - hb/ref_hb, NOT floored at 0, a heavier proof scores negative), and compatibility % (share of the row's listed Lean toolchains where the proof compiles). Benchmark score = mean over rows. Check: EM submitted 287/1372 tok, 4272/23499 HB, all toolchains -> (79.08 + 81.82 + 100)/3 = 86.97.
- Grader token rule: a run of alphanumeric or `._'` characters is one token, any other non-space character is one token, about 20 listed operators are exempt, whitespace, newlines and comments are free. A `;` costs one token, a newline costs none. Heartbeats come from `#count_heartbeats` and cover the whole declaration including statement elaboration.
- Banned by the official filter: native_decide, decide +native, axioms, top-level def/instance. `decide +kernel` is allowed. A Discord thread (Nov 4) reported that `set_option debug.skipKernelTC` lifted some leaderboard scores before it was blocked; our proofs use no `debug.*` option (scan done Nov 4). Options our proofs use: `smartUnfolding` (3 rows), `tactic.skipAssignedInstances` (1), `backward.isDefEq.lazyWhnfCore` (1). No `native_decide`, `ofReduceBool`, `implemented_by`, `unsafe`, custom elab or macro.

## Result (submission)
- Submitted proofs: `runs/submission/full-p14/proofs.jsonl` (sha256 0b8bdd98...). Code archive: `runs/submission/code.zip` sha256 c78b1621be7ec3b6a51c32c6643037af4c823190e1e9c4f81b45ab237474bdbe, built from main commit 505ab339.
- Expected combined score 82.65% (our local scorer, all 60 rows compiled). Last official score seen: 82.07% (p11 upload, Nov 4 morning). Official p14 score: PENDING (use macro \officialscore).
- Mean token reduction 70.09%, mean heartbeat reduction 78.53%, compatibility 100% on the official p10 breakdown (p10 official subscores: tokens 68.32, HB 76.32, zero-shot/compat 100).
- Local scorer vs official: matched within 0.02 at p8 (77.35 local vs 77.33 official); on the warm-up set within 0.6 on all 15 rows (Core 87.10 local vs 87.11 official). Token counter matches exactly; heartbeats can drift about 2.6% between machines.
- Per-row table: README.md section "What we submitted" -> "Rows (sorted by score, descending)": row, project, score, tokens ours/ref, heartbeats ours/ref, cost.
- Budget summary (README): total $117.57, mean $1.96, max $2.66 (exists_chartMatchingControlOn_of_metricSpace). README states costing: "Costs are each run's cost.json spend. The 13 warm-up rows are costed at $0.50 for the 3 Putnam rows, like the full Putnam rows, and $2.50 for the other 10. The FTheory containsPhenoCompletions row kept the reference proof; its cost is what its runs spent." Over the 51 rows with a full spend trace: mean $1.89, median $2.50, max $2.66. No row reached $3.00. Every submitted row stopped at our own $2.50 cap (passed by at most one call) or earlier.

## Leaderboard trajectory (official unless marked)
- Warm-up set (15 rows): v1 28.45 (5 rows) -> v2 59.4 (12 rows; grader DNS failure zeroed Core rows) -> v3 76.56 rank 10/27, then 84.41 rank 4/27 for the same file after organizers fixed the grader (Oct 10) -> v7 88.45 rank 7 (Oct 16) -> v8c 89.35 -> v8e 90.63 rank 6 (Oct 23). Leader then 93.06; our gap was mostly proof length (length axis 83.58 vs 88.75).
- Final benchmark (60 rows): p0 ~46 (estimate: warm-up rows plus reference proofs) -> p4 57.05 -> p5 62.29 -> p6 67.54 (#3) -> p7 73.0 (#2) -> p8 77.33 -> p9 80.02 -> p10 81.55 (#4) -> p11 82.07 -> p14 82.65 expected. Dates Nov 1 to Nov 4.
- Do not name other teams in the paper.

## Hardware and accounts
- One laptop: Intel Core i5-1135G7 (4 cores, 8 threads), 30 GB RAM, no GPU. Lean compiles are the bottleneck.
- Development runs billed Sol through a Codex (ChatGPT) subscription login and DeepSeek through an OpenCode Go subscription; the harness still counts every call at the model's list price (`models.yaml`), so subscription runs and paid runs have the same totals and the same stop. The reproduction config routes every call through OpenRouter (`--profile openrouter`). Owner wording rule: submission-facing text names the OpenRouter profile for reproduction. [Models writer: present list prices and the OpenRouter ids; whether to mention the subscription billing is an OWNER DECISION, mark it \ownerTODO.]
- DeepSeek peak pricing: OpenCode Go and OpenRouter bill DeepSeek at 2x list during weekday UTC 01:00-04:00 and 06:00-10:00; the harness applies the multiplier at settlement.

## Models (verify against models.yaml)
- Orchestrator: GPT-6.1 Sol, OpenRouter id `openai/gpt-6.1-sol`, OpenAI endpoint only, no fallbacks, thinking level high. List price $2.00 / $10.00 per M input/output tokens (check cache-read price in models.yaml).
- Workers (4 concurrent): DeepSeek V4.1 Flash, OpenRouter id `deepseek/deepseek-v4.1-flash-1017`, DeepSeek endpoint only, thinking low. List $0.15 / $0.60 per M.
- No embedding model, reranker or judge. Search is an SQLite index, not embeddings.
- Pi coding agent 1.4.0 runs both roles.
- Earlier models tried and dropped (history only): Qwen3.8-flash, Luna (Codex), GLM5.3-flash workers, MiMo 2.6 Pro, open-weights Qwen3.8-27B, Gemma4-31B, Leanstral on Modal GPUs.

## Pipeline (verify against docs/explanation/*.md and README)
- `arena campaign` plans runs; each row = one `arena run` child process. Steps: validate -> lease Lean -> init baseline (reference proof is the first node; nothing else) -> Lean health gate (exit 75 if reference fails) -> start Pi with `--no-builtin-tools --no-extensions` + `packages/arena-pi/extensions/arena.ts` -> team runs -> stop -> drain and choose -> `result.json`.
- Packet (<= 40,000 chars), the orchestrator's first message: task and scoring with the row's numbers (reference tokens, reference HB, token worth in HB), Lean version and scope, reference proof with price per step, per-line heartbeat profile and unattributed HB, goal state before each step, declarations used, ranked imported declarations. Built from two Lean commands in `arena/lean/` (context, profile) plus the floor (statement with `sorry`). No proof hints, no theorem-specific code.
- Search index: one SQLite file per (project, Lean version, imports); 60 rows need 52 files (~18 GB), built by `arena index build` (`arena/lean/index.lean`), downloadable via `./scripts/setup.sh` from HF dataset Hrushi/lean-refactor-arena-indexes.
- Team: Sol orchestrator + 4 DeepSeek worker slots (`WORKER_SLOTS`), plus one merge slot. Shared proof tools: compile (up to 4 drafts or one graph edit: splice, fill, merge), goal, search, read, scratch; plus card, ideas, diagnose. Sol only: delegate, await_results, jobs, cancel. Flags: `--cards` adds `patterns`; `--code-mode sol` adds `run` (JS snippet calling only proof tools) for Sol. Campaign defaults: cards on, code mode sol, all toolchains.
- Jobs: trim job (whole run, small token edits on newest best), token island, heartbeat island, family island (distinct structure), proof job, step job, merge job (harness-started when two or more jobs have new closed nodes). Islands end after `island_stale_turns` without a new island best. Gap rule: if Sol leaves a gap unanswered for `gap_sol_turns` of its requests, the harness starts the job itself.
- Idea board: the harness keeps lines of work (I1, I2...) and measured results; models name a line, the harness counts. Run state arrives as one hidden `arena-context` message per turn, not inside tool replies.
- Candidates form a graph (nodes, parents). Every new best is compiled on all of the row's toolchains; a version-failing candidate never becomes best (portable best). Full toolchain check of the best at every $0.50.
- Budget rule: after every model call the extension adds the call's actual cost (Pi `usage.cost.total`, priced from models.yaml) to the run total; at the limit the run stops. No estimates, no reservations, no per-actor or per-island caps. The crossing call may overshoot (max observed $2.66 on a $2.50 limit). `cost-ledger.jsonl` settle rows; Pi session files as a cross-check (`gap_usd`); unknown-usage calls are recorded as `accounting: unknown`, not zero. Price check against Pi's catalog before start. Code default `spend_limit_usd` is now $2.90; submitted runs used $2.50.
- Hidden stop rule: agents never see a finish or stop option until the last 10% of budget, because v5/v6 agents gamed a visible stop. Tool text never mentions speed or cost; agents see only remaining budget.
- Strategy cards: `agent-text/cards.json`, 20 cards (cut from 78), each a general Lean rewrite move with regex triggers, when/how, a before/after example, measured effect. Mined from development runs (which include benchmark-row runs) by `experiments/strategy-bank/mine_moves.py`; examples compiled by `verify_cards.py`; `leak_check.py` rejects any benchmark identifier or any 25-char piece of a benchmark proof. Disclosed in README; `--no-cards` turns them off.
- All model-facing text lives in `agent-text/`, not code. Core (`arena/`, `packages/arena-pi/`, `agent-text/`) never imports addons (`tests/test_core_boundary.py`).
- `arena submit --name NAME --runs RUN...`: select, static gate, cold gate (every listed toolchain, one at a time), ledger, emit `proofs.jsonl`; refuses two runs for one row.
- Lean runtime: shared Lean service, worker count N = clamp(min(cpus-1, (MemAvailable-5 GB)/3), 2, 10); measurement on one toolchain, others in background; health gate and breaker.

## Measured results and ablations (n is small; say so)
- Stock Codex out of the box vs harness, SKI row from scratch: neutral prompt 73.46 at $1.08 (quit on its own at 14 min, 0 subagents, 0 MCP calls); with delegation and 3 resumes 72.51 at $2.52; plus our packet 76.82 at $1.71 (cut by usage limit). Harness (v9, Sol+DS): 80.86 and 79.62 at $2.50; on the same run 69.8 at $0.50, 75.37 at $1.08, 78.54 at $1.71. The packet was the largest single lever (+4.3 between the two Codex variants).
- Bare agent swarms (8 agents, Gemini Flash and Grok, SKI): six of eight found the natural proof shape in minutes, then stalled near 263 tokens; best 67.04. A shared idea log collapsed 4 agents onto one route (0.82-0.89 similarity). The harness's value is the push from ~265 to ~130 tokens.
- Mechanical search: ~13,500 automated checks over 8 rows (closers, grind hints, case collapse, Mathlib tactics) found zero gains. Shorter proofs scored lower because removing a cheap explicit step (e.g. `subst_vars`) made later automation do the work at ~2x heartbeats (Fsub: 64 vs 71 tokens but 9.5k vs 4.9k HB, 89.48 vs 91.45). A sweep of 336 closer variants found no win. `grind`/`aesop` cost ~300+ HB per call.
- Golf (polishing one saved proof): three runs hit the same 63-64 token floor; Sol cost ~2x DS for no gain. Golf and seeding removed from the code.
- Code mode at $0.50 on SKI: guarded variants 65.2-66.8, below 69.8 without it; an unrestricted variant 71.3 (n=1). Kept for Sol only.
- Open-weights replay on recorded SKI turns: compile rate Qwen3.8-27B 42% vs DeepSeek 50%; Gemma 23%; Leanstral 24%. Best live Leanstral run 49.47 vs DeepSeek ~69. The small orchestrators never delegated. Closed track became the only path.
- GLM workers under DeepSeek orchestrator: 65.73 at ~$0.42 vs DeepSeek-only ~69.
- Model pilot (v6, 3 theorems): DeepSeek V4.1 Flash won all three (Core 86.07, PhysLib 88.25, CSLib 86.44); its structural rewrite came in the first 2-5 minutes for $0.02-0.04 and gave 73-83% of its total gain.
- Early lesson (v4): a naive single-agent session scored 76.72 on Core.InitsUpdatesComm vs 55-67 for the first harness runs, because one structural move (induction first) cut HB from 4251 to ~560 (~29 points) while the harness steered agents into token micro-edits. Rebuilt spec (v5) at $0.10: Qwen 62.7 -> 81.76, Luna 60.37 -> 74.72.
- Offline hybrids of runs beat single runs by 6-30 points on 4 theorems (v5), which motivated the harness merge job.
- v10 rewrite first trial regressed to 57-59 on SKI/Wick/EM from 67-80 because a mandatory whole-proof reshape step had been removed; restoring structural pressure (gap rule, islands) fixed it.
- Sol takes ~58-60% of spend; trim costs ~$0.015 per new best vs ~$0.13 for Sol.
- Yield per dollar on the final benchmark: first $0.50 ~30-50 points/$; resume $0.50->$1 ~18; fresh $1 on an already-run row ~9.
- Search-index bug (found Nov 4): `arena/search.py` filtered out declarations with `private = 1`, but Lean's module system mangles non-public declarations to `_private.<Module>.0.<name>`, hiding lemmas the row's file could legally use (Strata 697 of 884 files use `module`). After the fix (commit dfef5101, 52 indexes rebuilt; Strata visible names 1,717 -> 2,174) one fresh $0.75 run took `Lambda.denote_suffix_irrel` from 57.86 to 81.53 (481 -> 349 tokens, 2,981 -> 676 HB) via library lemmas `denote_Denotes`/`Denotes_denote`. Its first versions failed on v4.27.0 (a lemma exists only in v4.31.0); the harness's toolchain check reported it and the run fixed it itself.
- decide +kernel wall: FTheory rows are ~99.9% kernel heartbeats; Pauli rows have 40-60% of heartbeats in the statement itself (statement floor 42.7k HB R1, 62.8k R2), so legal methods cannot get far below the reference. A heavier-than-reference proof scores negative on HB (FTheory Q5 42.89 = (100 + 50 - 21.3)/3).
- Elaborator option probes: +/-2% noise.
- Tool latency: tools were 59-80% of actor wall time (Python process start per tool + CPU oversubscription); the final code makes read/search/jobs calls 2-3x faster (cached graph projection).
- Models game visible stop conditions (v5/v6) -> hidden stop rule.

## Rerun variance (Reproduction section)
- SKI at $0.50, six v10 reruns (reh1-reh6): 57.6 to 68.9.
- SKI at $2.50, two v9 runs: 80.86 and 79.62. Wick, three v9 runs: 79.81, 76.77, 78.42.
- Nov 4 d4 reruns on three Lambda rows at $1: 58.42, 48.96, 52.50 vs earlier 70.97, 73.89, 69.66 (lower budget than the originals).
- Clean reproduction reruns of archive code 505ab339, Nov 4-6, `--limit-usd 2.9 --replicates 1 --profile subscription`, one at a time (ONGOING; values via macros in main.tex):
  - EM (Electromagnetism...time_deriv_time_deriv_electricField_of_isExtrema): rerun 84.42 (333 tok / 5278 HB, all toolchains passed, stop at spend threshold $2.92, ~41 min wall clock) vs submitted 86.97. Trajectory: 73.8 at $0.54, 80.5 at $1.06, 83.4 at $1.68, 84.15 at $1.90, 84.42 final.
  - Wick, SKI, fundamental theorem, interleaved, Binius fold, Core.InitsUpdatesComm, putnam_1995_a3, putnam_1964_b2: pending.
- One $2.90 run used ~4% of the Codex weekly quota and ~27% of a 5-hour window.
- Wall clock: median ~0.8 h per $2+ run on the laptop (EM rerun 41 min). Full 60-row rerun at $2.90: up to $174 at list price, ~60-90 h on one lane on this laptop.

## Author
- Hrushikesh Pawar, independent researcher (solo). Contact hrushikesh.vpawar@gmail.com.
