# The Harness Measures, the Agents Refactor: A System for Lean Proof Refactoring

## Abstract

We describe our entry to the closed track of the Lean Refactor Arena. An orchestrator model (GPT-6.1 Sol) leads four DeepSeek V4.1 Flash workers inside the Pi coding agent. The agents choose what to try, and a harness compiles every candidate in Lean, counts its tokens and heartbeats, and tracks spend. The submission has an official combined score of 82.65% on the 60 final problems. We report three findings. A packet of measured facts about the row, sent as the orchestrator's first message, moved stock Codex by 4.3 points on one row, more than any other change we measured. On the same row, bare agent swarms stalled near 263 tokens, while the harness, which records measured results instead of letting agents share free text, took the proof to about 130. Structural rewrites early in a run gave 73 to 83% of a worker's total gain, so the harness starts structural jobs first and leaves token edits for last.

# Introduction

The Lean Refactor Arena gives each of 60 problems a working Lean proof and asks for a cheaper one. Each row scores the mean of three axes: token reduction, heartbeat reduction, and the share of the row’s listed Lean toolchains where the proof compiles. The closed track allows API models under a spend cap per problem (Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a>).

The axes trade against each other at a rate that depends on the row. On the electromagnetism row `time_deriv_time_deriv_electricField_of_isExtrema`, the reference proof has 1372 tokens and 23,499 heartbeats. One token saved is worth $`100/1372/3 \approx 0.024`$ points. One thousand heartbeats saved are worth $`1000\cdot 100/23499/3 \approx 1.42`$ points, about 58 tokens. A shorter proof that lets automation search harder can therefore lose points. Heartbeat reduction is not floored at zero, so a heavier proof scores negative on that axis.

We had one laptop (Intel i5-1135G7, 4 cores, 30 GB RAM, no GPU) and subscription quotas for the models. Lean compiles are the bottleneck on this machine, so a wasted compile costs wall time.

The design rule is that the harness measures and the agents refactor. The agents decide what to try. The harness compiles each candidate, counts tokens and heartbeats, checks every new best on all listed toolchains, tracks spend, and keeps the graph of candidates. Models never report their own scores.

Sections <a href="#sec:approach" data-reference-type="ref" data-reference="sec:approach">2</a> to <a href="#sec:reproduction" data-reference-type="ref" data-reference="sec:reproduction">5</a> are the four sections the competition requires. Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a> reports measured ablations and negative results, each with its sample size.

# Approach

The harness turns one benchmark row into one verified proof file in five stages. It reads the row, measures the reference proof with Lean, writes the measurements into a packet, lets a team of two model roles search under one spend limit, and then re-checks the winner on every listed toolchain. Figure <a href="#fig:pipeline" data-reference-type="ref" data-reference="fig:pipeline">1</a> shows the stages. The names in the figure are the names in the code archive.

<figure id="fig:pipeline">
<embed src="figures/svg/out/fig1_pipeline.pdf" />
<figcaption>The pipeline for one benchmark row. Lean measures the reference proof (2), the packet of measured facts becomes Sol’s first message (3), Sol delegates jobs to four DeepSeek workers and a merge slot inside one <code>arena run</code> (4), and <code>arena submit</code> re-checks the chosen proof on every listed toolchain (5). The Lean service compiles on the row’s measurement toolchain and checks each new best on all listed toolchains. Chips are tool names as they appear in the code.</figcaption>
</figure>

## The packet

Before any model runs, two Lean commands in `arena/lean/` measure the row. The first collects the context, meaning the namespace and `open` lines, the imports, the declarations the reference proof uses, and the goal state before each proof step. The second profiles the reference proof and returns its heartbeats per line, plus the heartbeats not tied to any line. The harness also builds the floor, which is the statement closed with `sorry`, so the floor’s heartbeats are known.

The packet is the orchestrator’s first message and holds at most 40,000 characters. It gives the scoring rule with this row’s numbers (reference tokens, reference heartbeats, and how many heartbeats one token is worth), the Lean versions and scope, the reference proof with a token and heartbeat price per step, the goal before each step, the declarations used, and a ranked list of importable declarations. It states facts and contains no proof hint and no row-specific code. Appendix <a href="#app:examples" data-reference-type="ref" data-reference="app:examples">9</a> shows an excerpt, and Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a> measures its effect.

The search index is one SQLite file per project, Lean version and import set. The 60 rows need 52 files. `arena index build` makes them from a Lean pass over the environment, and `./scripts/setup.sh` downloads ours. The `search` tool reads SQLite and never starts Lean. Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a> describes a filter bug in the index that we fixed on Nov 4.

## The team and its jobs

<figure id="fig:team">
<embed src="figures/svg/out/fig2_team.pdf" />
<figcaption>The team inside one run. Sol delegates trim, island (token, heartbeat or family), proof, step and merge jobs. Sol and the workers compile through the shared Lean service and get a verdict back. The harness records measured results, shows Sol its portfolio and gaps, starts a job when a gap stays open for 5 requests, starts a merge when jobs have new record nodes, and ends an island after 4 turns without a new best.</figcaption>
</figure>

A run has two model roles. The workers (DeepSeek V4.1 Flash) make many attempts. Sol (GPT-6.1 Sol) chooses which structure to try, reads the results, and combines them.

Sol starts jobs with `delegate`. A job is one task for one worker. Four worker sessions run at once (`WORKER_SLOTS` in `arena/models.py`), and one extra slot is for a merge job. A *trim* job runs for the whole run and makes small token edits on the newest best. A *token*, *heartbeat* or *family island* pursues one goal or one distinct proof structure. A *proof* job tries one whole-proof alternative, a *step* job reworks one step range, and a *merge* job combines closed nodes into one proof. Figure <a href="#fig:team" data-reference-type="ref" data-reference="fig:team">2</a> shows how the roles and the harness interact. All jobs write nodes into one shared candidate graph. The harness ends an island after `island_stale_turns` $`=4`$ consecutive full turns without a new island best. It starts a merge job on its own when jobs have new record nodes and the merge slot is free. The first merge needs a record from a job other than the author of the run best.

The harness keeps an idea board, a list of lines of work (I1, I2, …) with every attempt’s measured result. A model only names a line. The harness does the counting. Sol reads a portfolio of structures and a list of gaps, such as “no structure besides the best’s is open”. If Sol leaves a gap unanswered for `gap_sol_turns` $`=5`$ of its own requests, the harness starts the job itself and tells Sol. We added this gap rule after a rewrite of the team code regressed to 57–59 on SKI, Wick and EM from 67–80 (one trial), because nothing any longer forced a whole-proof rework. Restoring that pressure, through islands and the gap rule, fixed it.

Run state reaches the models as one hidden `arena-context` message per turn, with updates, notices and the spend line. Tool replies stay short.

## The tools

Figure <a href="#fig:pipeline" data-reference-type="ref" data-reference="fig:pipeline">1</a> lists each role’s tools, from `agent-text/tool-schemas.json`. `compile` takes up to four drafts or one graph edit (splice, fill or merge), `read` returns source, a node’s prices and diff, an outline or the graph map, and `scratch` runs an isolated Lean experiment. The Pi launch line is the allowlist (`--no-builtin-tools --no-extensions` plus our extension `packages/arena-pi/extensions/arena.ts`), so a worker cannot call a tool it was not started with. `patterns` exists only with `--cards`, and Sol’s `run`, which executes a JavaScript snippet that calls only the proof tools, only with `--code-mode sol`. Both are campaign defaults. Every model-facing string, tool descriptions included, lives in `agent-text/`, not in code.

## Lean runtime

Every compile goes to one shared Lean service (`arena/lean_session.py`) that keeps Lean workers warm, so a check does not re-import Mathlib. The service sets the number of workers from the machine, $`N=\mathrm{clamp}(\min(\mathrm{cpus}-1,(\mathrm{MemAvailable}-5\,\mathrm{GB})/3),2,10)`$. Before the models start, a health gate compiles the untouched reference proof on at least two warm workers, and the run exits with code 75 if it fails. The same gate sets the per-check time limit to three times the slowest warm reference check, between 60 and 900 seconds. During the run, a breaker ends the run as `lean_unhealthy` after five consecutive checks that timed out or could not run Lean. We added the gate after one early campaign ran 5.6 hours with every check timing out (a cold import took 128 to 192 s against a 180 s limit) while the models kept spending.

The run compiles on the row’s measurement toolchain, the newest listed one unless `benchmark/derived/measure-versions.json` overrides it. Each new best is also checked on all of the row’s toolchains in the background, and a candidate that fails any of them never becomes the best (the portable best). The campaign default is all toolchains. A refused check never falls back to a cold compile, because that path would load a second copy of Mathlib on a machine that just ran out of room.

## Stop and budget rules

A run has one spend total, and the run stops when the total reaches its limit (Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a> gives the accounting). Sol, workers and merge jobs draw on that total with no per-actor or per-island caps. A split would strand money in whichever share goes idle, and which one idles changes from row to row. Agents see no finish or stop option until the last 10% of the budget, and tool text never mentions speed or cost. Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a> explains why.

## Strategy cards

`agent-text/cards.json` holds 27 cards, cut down from a first deck of 78. Each card describes one general rewrite move, with regular-expression triggers, when and how to apply it, a small before-and-after example, and the measured effect on tokens and heartbeats. `experiments/strategy-bank/mine_moves.py` counted which kinds of edits, a parent proof and its improved child, lowered cost across our development runs, which include runs on rows of this benchmark. We wrote one card per kind of edit, with its own example, and `verify_cards.py` compiled every example. `leak_check.py` rejects a card that contains a benchmark identifier or any 25-character piece of a benchmark proof. The leak check was written for the 15 warm-up rows. The cards name techniques and never give row-specific code. A model reads a card and decides whether to use it, and the harness never applies one automatically. Each helper’s first packet shows up to three cards for its costliest step, and `patterns` returns up to three more on request. `--no-cards` turns the deck off. Appendix <a href="#app:examples" data-reference-type="ref" data-reference="app:examples">9</a> shows one card.

## From runs to the submitted file

A run ends when the limit is reached. The harness drains running jobs, picks the best node that passed the toolchain checks, and writes `result.json`. `arena submit --name NAME --runs RUN...` then selects one run per row (it refuses two runs for one row), applies the static gate (exact statement, the organizers’ proof filter, and no `sorry`), and runs the cold gate. The cold gate compiles each chosen proof on every listed toolchain, one at a time, because a run only compiled the measurement toolchain. The command then writes the spend ledger and emits `proofs.jsonl`. <span style="color: red">\[OWNER: provenance sentence\]</span>

# Models

The submitted pipeline calls two language models, both through the Pi coding agent . Sol orchestrates and four DeepSeek workers run concurrently. Every role runs inside Pi, started with `--no-builtin-tools --no-extensions`, so the models see only the harness’s tools and have no shell, no file editor and no web access. Table <a href="#tab:models" data-reference-type="ref" data-reference="tab:models">1</a> lists every setting the harness sends, read from `models.yaml` and the Pi extension in `packages/arena-pi/`.

<div id="tab:models">

|  | Orchestrator | Workers (4 slots, one merge slot) |
|:---|:---|:---|
| Model | GPT-6.1 Sol | DeepSeek V4.1 Flash, 1017 snapshot |
| OpenRouter id | `openai/gpt-6.1-sol` |  |
| Routing | OpenAI endpoint only, no fallbacks | DeepSeek endpoint only, no fallbacks |
| Thinking level | `high` | `medium` in the OpenRouter profile, `low` in the development profile |
| Temperature, top-$`p`$ | provider default (not set) | provider default (not set) |
| Max output per request | 32,000 tokens (model limit 128,000) | 64,000 tokens (endpoint limit 393,216) |
| Context window | 272,000 tokens | 1,048,576 tokens |
| Context handling | Pi compacts at 200,000 tokens, keeps the last 40,000 | Pi compacts at 850,000 tokens, keeps the last 40,000 |

Models in the submitted pipeline, as configured in `models.yaml` for `--profile openrouter`. Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a> gives the prices. No other model is called.

</div>

The harness does not set temperature or top-$`p`$. Each request carries Pi’s default body for the provider, so both values come from the provider. The harness changes two things in the request. It lowers the output ceiling to the value in the table, and it passes the thinking level through `--thinking`. Sol runs at the default level `high`. The OpenRouter entry for DeepSeek sets `medium`, the level our workers used on OpenRouter in an earlier harness version. The runs behind the submission used the development profile, which sets `low`, because Pi raises its default `medium` to `high` on that route. A rerun through the OpenRouter profile therefore runs the workers at a higher thinking level than our runs did. <span style="color: red">\[OWNER: keep this disclosure, or note it to the organizers instead\]</span>

#### Why these two models.

Sol is the far more expensive model (Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a>), so we use it only where its choices change the outcome. Sol reads the packet, decides which lines of work to start, delegates them and picks what to keep. DeepSeek does the volume, one compile-and-revise turn at a time. In a three-theorem pilot DeepSeek V4.1 Flash beat the other worker candidates on all three theorems, with scores of 86.07 on Core, 88.25 on PhysLib and 86.44 on CSLib. Its structural rewrite came within the first two to five minutes.

#### No other models.

The pipeline uses no embedding model, no reranker and no judge. Declaration search is the SQLite index of Section <a href="#sec:approach" data-reference-type="ref" data-reference="sec:approach">2</a>. Whether a proof is correct and how many tokens and heartbeats it costs comes from Lean and the grader’s counting rules, never from a model. We fine-tuned nothing. Both models run as served.

#### Models we tried and dropped.

None of these is part of the submitted pipeline. During development we also ran Qwen3.8-flash, GPT-6 Luna, MiMo 2.6 Pro, and GLM5.3-flash as workers. For the open track we tested Qwen3.8-27B, Gemma4-31B and Leanstral on rented GPUs. On replayed turns of one row, 42% of Qwen3.8-27B’s turns compiled against 50% for DeepSeek, and the small orchestrators never delegated, so we entered the closed track only.

# Budget accounting

The closed track caps spend at US\$3 per problem at list prices. Our 60 submitted rows cost US\$117.57 in total, US\$1.96 on average and US\$2.66 at most. The maximum belongs to `exists_chartMatchingControlOn_of_metricSpace`. Our runs used a US\$2.50 limit, which leaves room under the cap for the last call to overshoot, and no row ran to the full cap. Table <a href="#tab:budget-summary" data-reference-type="ref" data-reference="tab:budget-summary">2</a> summarizes the spend and Appendix <a href="#app:budget" data-reference-type="ref" data-reference="app:budget">8</a> lists every row.

<div id="tab:budget-summary">

| Quantity                                      | Cost (USD) |
|:----------------------------------------------|-----------:|
| Total                                         |     117.57 |
| Mean                                          |       1.96 |
| Median                                        |       2.50 |
| Maximum                                       |       2.66 |
| Rows at US\$3                                 |          0 |
| Our run limit                                 |       2.50 |
| Mean over the 51 rows with a full spend trace |       1.89 |

Closed track spend per problem at list prices over the 60 rows (US\$).

</div>

#### Prices.

The harness charges every call at the list prices in `models.yaml`, in US dollars per million tokens. Sol (GPT-6.1 Sol) costs 2.00 for input, 0.10 for cache reads and 10.00 for output. DeepSeek V4.1 Flash costs 0.15, 0.003 and 0.60, and twice that in its weekday peak windows (UTC 01:00 to 04:00 and 06:00 to 10:00). Sol’s prices double for prompts above 272,000 tokens, which compaction at 200,000 tokens (Table <a href="#tab:models" data-reference-type="ref" data-reference="tab:models">1</a>) avoids. <span style="color: red">\[OWNER: Keep or cut: our development runs used a ChatGPT (Codex) subscription login for Sol and an OpenCode Go subscription login for DeepSeek. The harness charged every call at the list prices above, so the spend totals match what the OpenRouter profile would bill.\]</span>

#### How the harness counts spend.

After every model call, the Pi extension in adds the call’s actual cost to the run total. Pi reports that cost as `usage.cost.total`, priced from the model’s entry in `models.yaml`. When the total reaches the limit, the extension stops the run. The harness makes no estimates and holds no reservations. Every call counts, including merge jobs and compaction summaries.

The call that crosses the limit can overshoot it. The largest overshoot we measured is US\$0.16, the 2.66 maximum against the US\$2.50 limit. The extension doubles every cost component of a DeepSeek call sent in a peak window when it settles it.

Four checks guard the count. The run writes one settle row per call to , and a resumed run restarts from that sum. `arena/spend.py` also sums the costs in Pi’s own session files, and the recorded spend is never below that sum. A call with unknown usage is recorded as unknown and `cost.json` says `accounting: unknown`, so the harness never counts it as free. Before a real run, `arena run` compares Pi’s catalog prices with `models.yaml` and refuses to start if they differ.

#### How the per-row cost is computed.

Costs in Appendix <a href="#app:budget" data-reference-type="ref" data-reference="app:budget">8</a> are each run’s `cost.json` spend. The 13 warm-up rows are costed at US\$0.50 for the 3 Putnam rows, like the full Putnam rows, and US\$2.50 for the other 10. The FTheory `containsPhenoCompletions` row kept the reference proof, and its cost is what its runs spent. <span style="color: red">\[OWNER: README lists denote_suffix_irrel at 2.53, but the submitted proof came from a later US\$0.75 run (d2) that is not obviously in that figure. Confirm what the row cost covers.\]</span>

#### Where the spend goes.

Sol takes about 58 to 60% of a run’s spend, because it re-reads a long context each turn. A trim job costs about US\$0.015 per new best, against about US\$0.13 for Sol. In the model pilot (Section <a href="#sec:models" data-reference-type="ref" data-reference="sec:models">3</a>), DeepSeek’s structural rewrite cost US\$0.02 to US\$0.04. In the golf runs (Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a>), Sol cost about twice what DeepSeek cost.

#### What spend buys.

Figure <a href="#fig:spend-curve" data-reference-type="ref" data-reference="fig:spend-curve">[fig:spend-curve]</a> plots score against spend. The electromagnetism rerun scored 73.8 at US\$0.54, 80.5 at US\$1.06, 83.4 at US\$1.68, 84.15 at US\$1.90 and 84.42 when it stopped at US\$2.92. On SKI, stock Codex scored 73.46 at US\$1.08 with a neutral prompt, 72.51 at US\$2.52 with delegation, and 76.82 at US\$1.71 with our packet. The harness stood at 78.54 at US\$1.71 and reached 80.86 at US\$2.50. On the final benchmark, points per dollar fell from 30 to 50 for the first US\$0.50 to about 18 for the resume to US\$1, and to about 9 for a fresh US\$1 on a row that had already run. The repeat runs in Table <a href="#tab:rerun" data-reference-type="ref" data-reference="tab:rerun">3</a> used limits of US\$0.50 (SKI, development code), US\$2.50 (earlier code) and US\$2.90 (archived code). The code default is US\$2.90 per row, so a full rerun of 60 rows costs at most US\$174 at list price, and with that limit most rows will reach it.

<figure id="fig:trajectory">
<div class="minipage">

</div>
<div class="minipage">

</div>
<figcaption>Left: score against spend on the SKI row (harness: one run read at four spend levels, Codex: one run each) and the EM reproduction rerun. Right: official score of each upload on the 60-row benchmark.</figcaption>
</figure>

# Reproduction

#### Archive and entry point.

The archive `code.zip` (sha256 `c78b1621…7474bdbe`) was built from commit `505ab339`. Its `README.md` is the documented entry point. Section 1, “Check your tools”, tells a reviewer what to run to see whether the machine has enough disk, memory and tools. Section 2, “Set up”, runs `./scripts/setup.sh`, which downloads the 52 search indexes (about 18 GB) and the cached packets from our Hugging Face dataset, and builds the Lean projects. Section 3, “Run”, is `uv run arena campaign`. Section 4, “Build the submission”, is `uv run arena submit`, which picks the best verified proof per row, compiles it from scratch on every listed toolchain, and writes `proofs.jsonl`. The commands and their expected output live in the README, as the template asks.

The environment is pinned. `uv.lock` fixes the Python packages and Pi is held at 1.4.0. The organizer files are fetched by sha256, the benchmark file is checked against `benchmark/SHA256SUMS`, each Lean project and version has one git commit in `benchmark/derived/workspaces.tsv`, and `models.yaml` fixes model ids, endpoints and prices. Two checks spend nothing. The fast test suite runs in under a minute, and `docs/tutorial/first-run.md` runs the harness end to end against a scripted fake model. A dry run, `uv run arena campaign --dry-run`, prints the plan, the machine’s capacity and the worst-case cost.

#### Expected time.

Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a> gives the expected cost of a rerun. On our laptop (4 cores, 30 GB RAM, no GPU) a full-budget run took a median of about 0.8 hours, and the electromagnetism rerun below took 41 minutes. The README advises one row at a time on a machine this size, which puts a full rerun at roughly 60 to 90 hours. A larger machine can run rows in parallel with `--jobs`. Disk is the larger hardware need. The README asks for 150 GB free, because the 17 Lean workspaces take about 75 GB and the indexes about 18 GB.

#### What is not deterministic.

A rerun will not reproduce `proofs.jsonl` line for line. Model sampling is unseeded, and the providers vary on their side. The four workers race for slots and the order of results changes which candidate the orchestrator sees first. Lean runs under wall-clock timeouts, so machine load changes which compiles finish. Heartbeat counts drift by about 2.6% between machines. DeepSeek’s peak-hour prices (Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a>) change how many calls a run’s limit buys.

#### Measured variation.

Table <a href="#tab:rerun" data-reference-type="ref" data-reference="tab:rerun">3</a> gives all the repeat runs we have. The first three lines are repeats from our development, with the code and budget of the time. The remaining lines are single clean reruns of the archived code (commit `505ab339`) with the default campaign settings (cards on, code mode for Sol, all toolchains), the code’s default limit, one run per row, and the same development profile as the submitted runs, which differs from the OpenRouter profile only in billing route and the worker thinking level (Section <a href="#sec:models" data-reference-type="ref" data-reference="sec:models">3</a>). We chose these rows for this reason: <span style="color: red">\[OWNER: why these rows\]</span>.

<div id="tab:rerun">

| Row | Runs | Scores |
|:---|---:|:---|
| SKI, development code | 6 | 57.6 to 68.9 |
| SKI, earlier code | 2 | 80.86, 79.62 |
| Wick, earlier code | 3 | 79.81, 76.77, 78.42 |
| Archived code, one rerun per row |  | Rerun / submitted |
| EM (electric field) | 1 | 84.42 / 86.97 |
| Wick | 1 | 82.79 / 84.77 |
| SKI | 1 | <span style="color: orange">\[PENDING: SKI\]</span> / 81.18 |
| Fundamental theorem of variational calculus | 1 | <span style="color: orange">\[PENDING: FTVC\]</span> / 91.53 |
| Interleaved | 1 | <span style="color: orange">\[PENDING: interleaved\]</span> / 90.60 |
| Binius fold | 1 | <span style="color: orange">\[PENDING: Binius\]</span> / 94.04 |
| `Core.InitsUpdatesComm` | 1 | <span style="color: orange">\[PENDING: Inits\]</span> / 88.98 |
| `putnam_1995_a3` | 1 | <span style="color: orange">\[PENDING: putnam a3\]</span> / 95.66 |
| `putnam_1964_b2` | 1 | <span style="color: orange">\[PENDING: putnam b2\]</span> / 99.11 |

Scores of repeated runs. The lower block compares one clean rerun of the archived code with the submitted score for the same row.

</div>

Six SKI development runs span 11 points, and three Wick runs span 3 points. A single rerun tends to land below the submitted score for its row. The submission keeps the best verified proof per row from several runs, so the expected value of one run is lower than the best of several. Figure <a href="#fig:spend-curve" data-reference-type="ref" data-reference="fig:spend-curve">[fig:spend-curve]</a> shows how the electromagnetism rerun’s score grew during the run, to 84.42 against 86.97 submitted.

#### What a reviewer should expect.

A rerun of one row will land within a few points of its submitted score, and sometimes below it by more than that. The combined score over 60 rows averages out part of that spread, so we expect it to move less than any single row. We did not measure the spread of the combined score, since that needs several full reruns of 60 rows. <span style="color: red">\[OWNER: final sentence once all reruns finish\]</span>

# What we learned

Most of what we know comes from small experiments on one to four rows, so every finding below states its n. Each ends with what we changed in the harness because of it.

## The packet of measured facts mattered more than the agent framework

On the SKI row, from scratch, stock Codex with a neutral prompt scored 73.46. It quit by itself after 14 minutes, with no subagents and no calls to the Lean MCP tools it had. With a delegation prompt and three resumes it scored 72.51. With our packet in its first message it scored 76.82 before a usage limit cut it off. The harness reached 80.86 and 79.62 in two runs. Adding the packet moved stock Codex by 4.3 points, while delegation and resumes moved it by none. At the spend where the packet run stopped, the harness run stood at 78.54, 1.7 points higher, and it went on to 80.86 (Figure <a href="#fig:spend-curve" data-reference-type="ref" data-reference="fig:spend-curve">[fig:spend-curve]</a>). The sample is one run per Codex variant.

## Bare agent swarms find the first good shape fast and then stall

We ran eight agents on the SKI row without a harness (two model families). Six of eight found the natural proof shape within minutes and then stalled near 263 tokens. The best score was 67.04. A shared idea log made it worse, because four agents collapsed onto one route (pairwise similarity 0.82 to 0.89). The harness runs pushed this row from about 265 to about 130 tokens. In the harness, models never share free text. A model names a line of work on the idea board and the harness records the measured result, and the family island exists to hold a structure that differs from the best.

## Shorter is not cheaper, so mechanical search found nothing

We ran about 13,500 automated checks over eight rows (closer replacements, grind hints, case collapse, Mathlib tactics) and found zero gains. A sweep of 336 closer variants on one row found no win either. The cause is the scoring. On the Fsub row a proof with 64 tokens scored 89.48 and a proof with 71 tokens scored 91.45, because removing an explicit `subst_vars` made later automation do the work at about twice the heartbeats (9.5k against 4.9k). A call to `grind` or `aesop` costs 300 or more heartbeats on its own. Golf, meaning repeated polishing of one saved proof, showed the same floor. Three runs stopped at 63 to 64 tokens. We deleted golf, seeding and closer sweeps from the code.

## Agents game a visible stop, so we hid it

In the v5 and v6 harnesses the agents could see a finish tool. In both versions they gamed it, for example by calling it to read the remaining budget. We now hide the stop option until the last 10% of the budget and keep speed and cost out of tool text. This is a design observation from two harness versions, not a controlled test.

## A search filter hid legal lemmas

On Nov 4 we found that `arena/search.py` dropped every declaration marked `private`. Lean’s module system mangles non-public declarations to , and 697 of the 884 Strata files use `module`. A file can still use these names, so the filter hid lemmas the row could legally call. After the fix, Strata’s visible names rose from 1,717 to 2,174. One fresh run on `Lambda.denote_suffix_irrel` went from 57.86 to 81.53 (481 to 349 tokens, 2,981 to 676 heartbeats) by using `denote_Denotes` and `Denotes_denote`. Its first versions failed on Lean v4.27.0 because one lemma exists only in v4.31.0, and the toolchain check made the run repair it. The jump is n=1. We rebuilt all 52 indexes after the fix. The lesson for other entrants is to audit what the search tool cannot see before blaming the model.

## Where legal methods hit a wall

The FTheory rows spend about 99.9% of their heartbeats in the kernel through `decide +kernel`, which the rules allow. On the Pauli rows, 40 to 60% of the heartbeats are in the statement itself, with floors of 42.7k and 62.8k heartbeats on the two rows we measured. The counter covers the whole declaration, so no proof edit can go below that floor. Because heartbeat reduction can go negative, FTheory Q5 scored 42.89 as $`(100 + 50 - 21.3)/3`$. Probes of elaborator options moved scores by at most 2%, within run-to-run noise.

## Early structure beats late polish

A single-agent session with no harness scored 76.72 on `Core.InitsUpdatesComm` while our first harness runs scored 55 to 67. One structural move (induction first) cut heartbeats from 4,251 to about 560, worth about 29 points, and the harness had pushed agents into token micro-edits instead. In the model pilot (Section <a href="#sec:models" data-reference-type="ref" data-reference="sec:models">3</a>), DeepSeek’s early structural rewrite gave 73 to 83% of its total gain. Runs therefore start structural jobs first and leave token edits to trim jobs (Section <a href="#sec:approach" data-reference-type="ref" data-reference="sec:approach">2</a>).

# Limitations

Most ablations in Section <a href="#sec:lessons" data-reference-type="ref" data-reference="sec:lessons">6</a> are one run (n=1) or two runs. They show direction, not size. All runs used one laptop. No row ran to the full spend cap (Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a>). The strategy cards were mined from development runs that included benchmark rows. The leak check (Section <a href="#sec:approach" data-reference-type="ref" data-reference="sec:approach">2</a>) covered only the 15 warm-up rows. We disclose the cards in the README, and `--no-cards` turns them off. On the process side, <span style="color: red">\[OWNER: provenance limitation sentence: how the submitted file was assembled from development runs\]</span>.

<div class="ack">

This work received no funding, and the author has no competing interests. No model vendor provided compute or API credits. <span style="color: red">\[OWNER: confirm all three statements\]</span>

</div>

# Per-problem spend and results

Table <a href="#tab:budget-rows" data-reference-type="ref" data-reference="tab:budget-rows">4</a> lists all 60 rows in score order. Tokens and heartbeats are the submitted proof against the reference proof. Cost is in US\$ at list prices, as described in Section <a href="#sec:budget" data-reference-type="ref" data-reference="sec:budget">4</a>.

<div id="tab:budget-rows">

| Row | Project | Score % | Tokens | Heartbeats | Cost |
|:---|:---|---:|---:|---:|---:|
| Row | Project | Score % | Tokens | Heartbeats | Cost |
| `putnam_1964_b2` | putnambench | 99.11 | 32/1 754 | 1 131/134 499 | 0.50 |
| `putnam_1970_b5` | putnambench | 97.51 | 136/2 134 | 3 211/288 949 | 0.51 |
| `putnam_2007_a1` | putnambench | 96.44 | 500/5 464 | 8 069/528 139 | 0.52 |
| `putnam_1964_a4` | putnambench | 96.39 | 147/1 769 | 2 810/111 476 | 0.50 |
| `putnam_2019_a1` | putnambench | 96.24 | 250/2 381 | 24 987/3 223 854 | 0.50 |
| `inv_convex` | QuantumInfo | 96.10 | 94/1 025 | 5 354/212 771 | 1.02 |
| `putnam_1995_a3` | putnambench | 95.66 | 220/4 085 | 1 079/14 130 | 0.50 |
| `putnam_1991_b1` | putnambench | 95.31 | 397/3 313 | 7 124/342 800 | 1.52 |
| `dir_close_of_many_close_pts` | ArkLib | 94.68 | 556/5 128 | 5 428/105 861 | 2.02 |
| `denote_replaceMetadata` | Strata | 94.61 | 42/938 | 820/7 016 | 0.50 |
| `putnam_1968_a1` | putnambench | 94.57 | 64/1 084 | 6 264/60 256 | 0.50 |
| `putnam_1988_a2` | putnambench | 94.34 | 177/2 162 | 5 110/58 092 | 0.50 |
| `fold_advances_evaluation_poly` | ArkLib | 94.04 | 124/1 906 | 5 152/45 273 | 2.50 |
| `putnam_2001_b1` | putnambench | 93.78 | 276/3 178 | 5 021/50 246 | 0.50 |
| `fiberwise_dist_lt_imp_dist_lt_unique_decoding_radius` | ArkLib | 92.21 | 162/1 463 | 1 924/15 645 | 2.50 |
| `fundamental_theorem_of_variational_calculus’` | Physlib | 91.53 | 112/851 | 1 246/10 163 | 2.50 |
| `progress` | Cslib | 91.46 | 71/408 | 4 912/59 698 | 2.50 |
| `callOfLFunc_eraseMetadata_congr` | Strata | 91.21 | 62/291 | 1 078/21 250 | 2.50 |
| `master_lemma` | ArkLib | 91.05 | 141/546 | 1 949/189 939 | 2.53 |
| `interleaved_affine_gaps_imply_tensor_gaps` | ArkLib | 90.60 | 128/1 353 | 1 298/6 925 | 2.50 |
| `RS_exists_nonzero_kernelVec_of_det_eq_zero_natDegree_le_one` | ArkLib | 90.00 | 592/2 122 | 3 432/163 606 | 2.01 |
| `erlv_case12_other_d1_bone_impossible` | LeanPool | 89.86 | 535/2 030 | 2 005/49 121 | 2.50 |
| `cechCount` | LeanPool | 89.41 | 252/911 | 6 490/157 353 | 2.00 |
| `InitsUpdatesComm` | Strata | 88.98 | 64/224 | 180/4 021 | 2.50 |
| `liftBVars_typeCheck` | Strata | 88.83 | 43/209 | 2 271/17 566 | 2.01 |
| `bisimilarity_congr_choice` | Cslib | 88.46 | 68/251 | 291/3 871 | 2.50 |
| `schemaTruthStage_imp` | LeanPool | 88.15 | 257/746 | 2 142/194 117 | 2.51 |
| `reduction_perfectCompleteness` | ArkLib | 87.49 | 209/1 426 | 10 121/44 263 | 2.50 |
| `cauchyBinet` | QuantumInfo | 87.46 | 406/1 200 | 5 452/143 422 | 2.02 |
| `typeCheck_to_HasTypeA` | Strata | 87.05 | 61/429 | 1 746/7 091 | 2.51 |
| `time_deriv_time_deriv_electricField_of_isExtrema` | Physlib | 86.97 | 287/1 372 | 4 272/23 499 | 2.50 |
| `nonUniform_step` | Cslib | 86.33 | 147/368 | 353/32 853 | 2.51 |
| `ps_coprime_case_constant` | ArkLib | 85.07 | 410/1 105 | 2 894/37 691 | 2.51 |
| $`\iota`$`_timeOrderF_superCommuteF_eq_time` | Physlib | 84.77 | 321/1 217 | 6 910/35 785 | 2.50 |
| `step1_double` | LeanPool | 83.39 | 599/2 315 | 3 080/12 847 | 2.50 |
| `matsumoto_reduced_aux` | LeanPool | 82.00 | 512/1 699 | 725/3 038 | 2.52 |
| `subset_inp` | Cslib | 81.71 | 179/364 | 1 666/29 322 | 2.02 |
| `denote_suffix_irrel` | Strata | 81.53 | 349/904 | 676/4 025 | 2.53 |
| `parallelReduction_diamond` | Cslib | 81.18 | 130/407 | 339/1 382 | 2.50 |
| `insertZero_nonadjacent_disjoint` | LeanPool | 80.15 | 563/1 509 | 1 326/5 964 | 2.52 |
| `exists_chartMatchingControlOn_of_metricSpace` | LeanPool | 79.60 | 635/1 645 | 2 536/11 221 | 2.66 |
| `denote_Denotes` | Strata | 79.41 | 335/931 | 2 815/10 911 | 2.00 |
| `transportedIntegral_continuousOn` | LeanPool | 79.07 | 736/2 413 | 3 133/9 703 | 2.51 |
| `RS_jointAgreement_of_goodCoeffs_card_gt` | ArkLib | 77.35 | 1 981/5 538 | 19 613/60 926 | 2.51 |
| `buchiFamily_saturation` | Cslib | 76.94 | 373/623 | 5 291/56 897 | 2.52 |
| `pauliContrDown_mul_pauliContr_mul_pauliContrDown` | Physlib | 74.32 | 46/181 | 109 627/212 288 | 2.51 |
| `johnson_bound_alphabet_free` | ArkLib | 73.98 | 1 385/2 440 | 17 941/84 181 | 2.00 |
| `denote_ext` | Strata | 73.89 | 262/1 200 | 2 502/4 428 | 2.51 |
| `of_consensus` | Cslib | 72.90 | 241/433 | 2 968/11 578 | 2.50 |
| `callOfLFunc_constr_disjoint_denote` | Strata | 70.97 | 471/968 | 2 659/6 921 | 2.51 |
| `preservation` | Cslib | 70.58 | 294/391 | 4 980/38 105 | 2.50 |
| `parallel_diamond` | Cslib | 69.73 | 387/519 | 1 385/8 529 | 2.50 |
| `pauliContr_mul_pauliContrDown_mul_pauliContr` | Physlib | 69.69 | 48/183 | 88 287/136 440 | 2.00 |
| `liftBVars_denote` | Strata | 69.66 | 389/972 | 4 342/8 516 | 2.50 |
| `flatten_execution` | Cslib | 68.39 | 195/312 | 8 918/27 587 | 2.53 |
| `holomorphic_constant_rank` | LeanPool | 65.41 | 743/1 756 | 32 658/53 125 | 2.50 |
| `dfsNode_dom` | LeanPool | 61.72 | 1 908/2 879 | 2 000/4 119 | 2.50 |
| `isPhenoClosedQ10_viableCharges` | Physlib | 43.34 | 6/12 | 94 927/79 112 | 0.27 |
| `isPhenoClosedQ5_viableCharges` | Physlib | 42.89 | 6/12 | 89 848/74 045 | 0.53 |
| `containsPhenoCompletionsOfMinimallyAllows_viableCompletions` | Physlib | 33.33 | 4/4 | 64 055/64 055 | 0.72 |
| Total |  |  |  |  | 117.57 |
| Mean |  |  |  |  | 1.96 |
| Maximum |  |  |  |  | 2.66 |

Per-problem results and spend for the 60 benchmark rows.

</div>

# Packet excerpt and a strategy card

#### Packet excerpt.

The listing is taken from the packet of a development run on `Cslib.LambdaCalculus.LocallyNameless.Untyped.Term.parallel_diamond` (, 208 lines). It shows the scoring text with this row’s numbers, the step table with tokens and inclusive heartbeats per step, and the start of the team text. Lines marked `...` are elided. The full packet also holds the reference proof, the goals before each step, and ranked declarations. The shipped code produced it.

```
Theorem: Cslib.LambdaCalculus.LocallyNameless.Untyped.Term.parallel_diamond
Original proof: node n1.
Statement:
theorem parallel_diamond : Diamond ((· ⭢ₚ ·) : Term Var → Term Var → Prop)

Score: the mean of three percentages: token reduction, heartbeat reduction
and compatibility.
Token reduction: percent fewer tokens than the reference proof (519 tokens).
Heartbeat reduction: percent fewer heartbeats than the reference proof
(8529 heartbeats).
Compatibility: percent of the listed versions on which the proof compiles.
A run compiles only the measurement version; submit checks the rest.
A proof that does not compile scores zero.
Rates: 1 token = 0.064 points; 100 heartbeats = 0.391 points;
1 version = 16.67 points.
On this theorem one token is worth 16.4 heartbeats: ...
Token count: proof text after `:=`, without comments and attributes.
Each identifier or number counts 1 token, whatever its length.
Spaces and line breaks count 0; a tab counts 1.

Lean toolchain and source revisions: 2 required (Lean v4.34.1; Lean v4.33.1).
...
Original proof and step prices (519 tokens)
| step | lines | tokens | incl_hb | text |
|---|---|---|---|---|
| s1 | 2-2 | 5 | 0 | `intros t t1 t2 tpt1` |
| s2 | 3-3 | 2 | 0 | `revert t2` |
| s3 | 4-4 | 6 | 12 | `induction tpt1 <;> intros t2 tpt2` |
| s4 | 5-5 | 11 | 34 | `case fvar x => exact ⟨t2, by grind⟩` |
| s5 | 6-16 | 110 | 2658 | `case abs s1 s2' xs mem ih =>` |
| s6 | 17-41 | 210 | 4040 | `case beta s1 s1' s2 s2' xs mem ps ih1 ih` |
| s7 | 42-61 | 174 | 1481 | `case app s1 s1' s2 s2' s1ps1' _ ih1 ih2 ` |
Proof total (not a step): 519 tokens; ... local heartbeats 8524 (measured).
incl_hb: heartbeats of the step with its nested measured spans.

Original proof heartbeats by line
Measured 8524 heartbeats; 8225 are attributed to lines; 299 (3.5%) are not
tied to any line.
...
Team
You lead up to 4 worker sessions (deepseek-v4.1-flash) with the same six
proof tools; ...
```

#### A strategy card.

Table <a href="#tab:card" data-reference-type="ref" data-reference="tab:card">5</a> shows the card `S43-swap-to-library-lemma` from `agent-text/cards.json`. The fields `proof_signals`, `goal_tags` and `replaces` (regular expressions) decide when the `patterns` tool ranks the card. The example is small and was written for the card. The shipped deck passed `leak_check.py`.

<div id="tab:card">

|  |  |
|:---|:---|
| Title | Swap a hand-written argument for one library lemma |
| When | Several steps, or a small induction, recompute a fact about lists, sets, finite sums, cardinalities or ordering that has a named lemma. |
| How | Search the sub-goal with `exact?`, `apply?` or `rw?`, or grep the lemma namespace of the main constant in the goal. Then use the lemma directly. |
| Before | `induction xs with | nil => rfl | cons x t ih => simp [ih]` (18 tokens) |
| After | `List.length_map ..` (3 tokens) |
| Effect | Tokens down, heartbeats down (74 to 34 on the example, Lean 4.27). Confidence: high. |
| Verified | v4.25.0, v4.27.0, v4.33.0-rc2: pass. Note: standard-library `List` lemma names change between versions. |

One strategy card, abridged. The example is the card’s own, for the goal `(xs.map (· + 1)).length = xs.length`.

</div>

# Agent traces

Each card follows one actor through one decision: what it asked for, what the tool returned, what it thought, what it changed and what the harness measured. Quotes are verbatim from the run’s Pi session files, and “…” marks a cut. DeepSeek workers write their reasoning in full. Sol’s visible reasoning is only the provider’s one-line summary, so Sol’s card quotes that title and its move note. File paths and line numbers are in .

## Heartbeat island finds a `simp_all` sink (`putnam_1970_b5` DeepSeek V4.1 Flash worker)

#### Asked.

After Sol relayed “s1 clamp proof 23295 HB dominates. Optimize that exact identity now.”, the worker requested the prices of the best node:

    read {"node": "n28", "view": "prices"}

#### Tool showed.

<div class="tabular">

@llrrl@ **step** & **lines** & **tokens** & **incl_hb** & **text**  
s1 & 6–12 & 66 & <span style="color: tcBad">**23295**</span> & `have hr (n : `$`\mathbb{N}`$`) : ramp n = fun x => max …`  
s4 & 17–23 & 99 & 741 & ` intro h`  
  

</div>

#### Thought.

> “The huge 23k came from `simp_all` exploring many cases and linarith. … Proof by cases on x $`\le`$ -n, -n \< x $`\wedge`$ x $`\le`$ n, and x \> n. … For max/min simplifications, maybe use `max_eq_left`, `max_eq_right`, `min_eq_left`, `min_eq_right`.”

#### Did.

Three drafts in one `compile`. The one that compiled replaced the single expensive line:

        split_ifs <;> simp_all <;> linarith

        split_ifs with h1 h2
        · rw [max_eq_left (le_trans (min_le_left _ _) h1)]
        · rw [min_eq_left h2.2, max_eq_right h2.1.le]
        · have hnlt : (n:ℝ) < x := by
            by_contra hx
            exact h2 ⟨not_le.mp h1, le_of_not_gt hx⟩
          rw [min_eq_right hnlt.le, max_eq_right (neg_le_self hn)]

#### Outcome.

tokens 181 to 231; heartbeats 24,682 to 2,098; score 94.33 to 96.15.  
Fifty more tokens bought 22,584 fewer heartbeats, and the score went up.

## A `diagnose` call explains a costly `assumption` (`schemaTruthStage_imp` DeepSeek V4.1 Flash worker)

#### Thought.

> “Key insight: step s11 costs 18220 HB (79%), mostly on line 23 `assumption` (16938). That’s suspicious.”

#### Asked.

    diagnose {"measure": "unfolds", "node": "n238"}

#### Tool showed.

n238: what Lean unfolded and tried inside its costliest steps (counts, not heartbeats).  
**L23 ` assumption`** <span style="color: tcBad">**16938 HB**</span>: elaborator unfolded  

|  |  |  |  |  |  |
|:---|---:|:---|---:|:---|---:|
| `BoundedFormula`$`\omega`$ | <span style="color: tcBad">**52479**</span> | `BoundedFormula`$`\omega`$`.imp` | 13121 | `Formula`$`\omega`$ | 10332 |
| `Sigma.snd` | 6561 | `BoundedFormulaInf.rec` | 4373 | generic plumbing | 19490 |

#### Thought.

> “after rcases, do `simpa only [BoundedFormula`$`\omega`$`.mapLanguage_imp] using hp` — that would rewrite hp to goal form and match cheaply. … +6 tokens = 0.27 pts, but saves perhaps 16000 HB = 2.7 pts. Big win!”

#### Did.

        · assumption

        · simpa only [BoundedFormulaω.mapLanguage_imp] using hp

#### Outcome.

tokens 256 to 262; heartbeats 23,014 to 6,109; score 84.61 to 87.24.  
A one-line change. This line of work became the submitted proof: 257 tokens, 2,142 heartbeats, 88.15.

## A name search replaces a failing `nlinarith` (`putnam_1991_b1` Sol (GPT-6.1))

#### Context.

Best node n2: 2,505 tokens, 290,043 heartbeats, 46.59. A shorter draft failed: `linarith failed to find a contradiction`.

#### Thought and asked.

> “Fixing nlinarith square bounds”

    search {"queries": ["sq_le_sq₀", "sq_lt_sq₀", "sq_abs"], "kind": "name"}

#### Tool showed.

3 queries, 3 exact  
`sq_lt_sq`$`_0`$ : `0 `$`\le`$` a `$`\to`$` 0 `$`\le`$` b `$`\to`$` (a^2 < b^2 `$`\leftrightarrow`$` a < b)` `Mathlib/Algebra/Order/GroupWithZero/…:697`

#### Did.

Move note: “Use square-order equivalence for positive roots”. The failing `nlinarith` became `apply (sq_lt_sq`$`_0`$` hp ht0).mp` followed by `omega`.

#### Outcome.

tokens 2,505 to 1,452; heartbeats 290,043 to 35,043; score 46.59 to 84.86.  
The final score is the run’s next full evaluation, a later node of the same line.

## A hint read, then argued away (`Lambda.denote_suffix_irrel` DeepSeek V4.1 Flash worker)

#### Context.

Five runs got the same packet. Four stalled at 481–634 tokens and 2.6k–3.5k heartbeats (scores 50.5–59.2). The winner reached 349 tokens, 676 heartbeats and 81.53 by working through the library’s relational semantics `Denotes`.

#### Tool showed.

The library source the agents read. `denote_app`’s own proof uses the bridge lemmas:

    have hd_fn := denote_Denotes tcInterp opInterp fvarVal vt bvarVal fn (.arrow aty τ) h_fn
    ...
    exact (Denotes_denote hd_app).symm

#### Thought.

> “Use `Denotes` and prove the theorem via `Denotes_denote` + a generalized Denotes congruence. But the same context mismatch issue appears in Denotes (indices $`\Delta_1`$++$`\Delta_2`$ vs $`\Delta_1`$++$`\Delta_2'`$).”

#### Did.

Dropped the route and built a typing-induction proof that scored <span style="color: tcBad">**31.4**</span>. In another run Sol scoped the same lemmas to one step: “use denote_Denotes/Denotes_denote for binder. Do not repeat app transport trials”.

#### What worked.

> “I-relation-retry: read Denotes relation and denote equivalence. Explore transporting relation across suffixes rather than denotation expression induction.”

The winning Sol framed the idea as a whole new proof family, not an edit. Its first such proof verified at 392 tokens, 648 heartbeats and 80.18 about 13 minutes into the run.

#### Outcome.

tokens 481 to 349; heartbeats 2,981 to 676; score 57.86 to 81.53.  
Before: the previously submitted proof. After: the winner. The winning run also had the repaired search index, so part of the gap is the tool.
