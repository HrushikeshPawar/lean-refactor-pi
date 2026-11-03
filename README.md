# Lean Refactor Arena harness

Official combined score: **81.55%**, with 60 of 60 rows compiled (closed-source LLM track). Total spend $102.55, mean $1.71 per problem, maximum $2.53 (the track cap is $3.00). Mean token reduction 68.3%, mean heartbeat reduction 76.3%. The per-row table is at the end of this file.

The idea:

- An orchestrator model (GPT-6.1 Sol) leads four worker agents (DeepSeek V4.1 Flash) inside the Pi coding agent.
- The harness measures. The agents refactor.
- Each run starts from the benchmark's reference proof.
- Each row gets a packet: context, the heartbeat profile's hot spots, and the floor. Offline search indexes answer lemma lookups.
- Candidates form a graph with islands for tokens, heartbeats and structure, plus merge and trim jobs.
- Every new best is compiled on all of the row's Lean toolchains.
- Spend stops at $2.50 per problem.

`arena submit` then collects the best verified proof per row into `proofs.jsonl`, the file the competition accepts.

## 1. Check your tools

Run each command from the repository root. Stop and install anything that is missing or does not match. The output below is from our machine; versions of `uv`, `elan`, `node`, `git` and `curl` may differ, `pi` may not.

```console
$ uv --version
uv 0.13.6 (x86_64-unknown-linux-gnu)
```

If the command is missing, install uv: <https://docs.astral.sh/uv/getting-started/installation/>.

```console
$ elan --version
elan 4.2.4 (227caca13 2026-08-25)
```

If the command is missing, install elan: <https://github.com/leanprover/elan#installation>, then open a new shell.

```console
$ lean --version
# Any version is fine. elan picks the Lean toolchain; setup installs the ones the rows need.
Lean (version 4.35.0, x86_64-unknown-linux-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)
```

If this fails, elan has no default toolchain yet. Run `elan default stable`, or skip this check: `scripts/setup.sh` installs the toolchains itself.

```console
$ node --version
v26.13.0
```

Node.js 22.19 or newer is needed. Install it from <https://nodejs.org/>.

```console
$ pi --version
1.4.0
```

The output must be exactly `1.4.0`. Otherwise run `npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.4.0`. The Pi extension in `packages/arena-pi` needs no `npm ci`.

```console
$ git --version
git version 2.56.0
```

If the command is missing, install git with your package manager.

```console
$ curl --version | head -1
curl 8.18.0 (x86_64-pc-linux-gnu) libcurl/8.18.0 OpenSSL/3.5.5 zlib/1.3.1 brotli/1.2.0 zstd/1.5.7 libidn2/2.3.8 libpsl/0.21.2 libssh2/1.11.1 nghttp2/1.68.0 librtmp/2.3 mit-krb5/1.22.1 OpenLDAP/2.6.10
```

If the command is missing, install curl with your package manager.

```console
$ df -h .
# Expected: one line for the disk holding this directory, with at least 150G in the Avail column
# (or about 20G if your Lean projects are already built elsewhere; see step 2).
Filesystem      Size  Used Avail Use% Mounted on
...
```

Linux with at least 150 GB free in the `Avail` column is needed. The 17 Lean workspaces (project and version pairs) of the 60 rows take about 75 GB here. Free space elsewhere or use another disk if it is less.

```console
$ free -g
# Expected: about 30 (GB) or more in the Mem: total column; the available column matters most.
               total        used        free      shared  buff/cache   available
Mem:            ...
```

About 30 GB of RAM in the `total` column is a good size: every Lean process loads Mathlib. With less, use `--lean-workers 1` or `2` when you run (see below).

You also need an OpenRouter API key. The DeepSeek endpoint requires the account's paid-training privacy setting to be allowed.

## 2. Set up

```console
$ ./scripts/setup.sh
# ... downloads and Lean builds; the first run takes hours. The last lines on a finished machine:
ok   putnam_2019_a1
GO: 60 rows, 17 versions needed, 0 missing, 0.0 GB needed vs 94.0 GB free
setup: done.
```

The script stops with a message if a tool from step 1 is missing. Then it:

1. Runs `uv sync` (Python packages, exact versions from `uv.lock`).
2. Runs `uv run arena fetch-official`, which downloads the organizer files (grader, token counter, benchmark, heartbeats) and checks each by sha256 against the pins in `pyproject.toml`.
3. Downloads the search indexes (one SQLite file per row, 52 files) from <https://huggingface.co/datasets/Hrushi/lean-refactor-arena-indexes> into `runs/cache/index/`. Each file is kept only if its sha256 matches `benchmark/derived/index-sha256.txt`.
4. Downloads the packet caches (the per-row context, profile and heartbeat floor that a fresh run reads at start) from the `packet-cache/` folder of the same dataset into `runs/cache/`, listed in `benchmark/derived/packet-cache.txt`. A file already present is never replaced. A file that fails to download is built by the run itself. `./scripts/setup.sh --skip-indexes` skips steps 3 and 4.
5. Runs `uv run arena provision --primary`, which clones each Lean project and builds the Lean version each row is scored on. Then `uv run arena provision --rest` builds the other versions, which `arena submit` needs for its cold checks. Rows that share a project at the same commit share one workspace. One workspace took 5 to 50 minutes here. Provisioning is idempotent.
6. Runs `uv run arena bench check`. The last line must read `GO: 60 rows, 17 versions needed, ...`.
7. Creates `.pi-agent` (an empty Pi agent directory) and, if it is missing, `.env` from `.env.example`.

If the script reports a `FAILED` or `index FAILED` line, run it again until none appears. A run whose search index is missing gets empty search results without an error, so do not skip this. `ls runs/cache/index/*.sqlite | wc -l` should print `52`.

If you already have the Lean toolchains and the benchmark's Lean projects built, point setup at them first, so it links them instead of cloning and building (about 75 GB and hours):

```console
$ export ARENA_WORKSPACES_DIR=/path/to/your/lean/projects   # colon-separated if there are several
$ uv run arena provision --check
# One line per project and Lean version; "found at" means it is reused as is.
arklib       v4.30.0        toolchain ok       found at /path/to/your/lean/projects/arklib-v4.30.0  (9 modules)
arklib       v4.31.0        toolchain ok       found at /path/to/your/lean/projects/arklib-v4.31.0  (9 modules)
...
strata       v4.31.0        toolchain ok       found at /path/to/your/lean/projects/strata-v4.31.0  (7 modules)
17 found, 0 missing
```

A project counts as found when its git commit equals the pinned one and the row's modules are built. Anything reported missing is built by `./scripts/setup.sh`; elan installs only the toolchains it lacks. `--check` builds nothing.

Then put your key in `.env`:

```console
$ $EDITOR .env        # set OPENROUTER_API_KEY=...
```

Check the setup:

```console
$ uv run arena doctor
                                  Arena doctor                                  
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Check                  ┃ Status ┃ Detail                                     ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Pins                   │ ok     │ Pi 1.4.0 (pinned 1.4.0)                    │
│ Vendor files           │ ok     │ arena-space: 6 files match da5f650;        │
│                        │        │ lean-refactor: 2 files match a2372ca       │
│ Benchmark hash         │ ok     │ d53690b057f9972f44643678ee6b5eee7a66f56e1… │
│                        │        │ (expected                                  │
│                        │        │ d53690b057f9972f44643678ee6b5eee7a66f56e1… │
│ Official token counter │ ok     │ 60 rows match                              │
│ Model price table      │ ok     │ Pi catalog prices match                    │
│ Measure versions       │ ok     │ no overrides                               │
└────────────────────────┴────────┴────────────────────────────────────────────┘
```

Every row must show `ok`. If one does not, its Detail column says what to fix; the usual causes are a wrong Pi version (step 1) or missing organizer files (rerun `./scripts/setup.sh`).

Then check that Pi and both models work, and that our cost accounting matches your OpenRouter bill. This makes one short call per model and spends a few cents at most:

```console
$ uv run arena check-models
# The DeepSeek line is our real output; the Sol line shows the expected shape. Your token counts and costs will differ:
pi 1.4.0; OPENROUTER_API_KEY from .env
model                   answered  calls  tokens in/out/cache  harness cost  OpenRouter cost  diff
gpt-6.1-sol-or          yes       1      <in>/<out>/<cache>   $0.00xxxx     $0.00xxxx        +0.000000
deepseek-v4.1-flash-or  yes       2      5399/88/5504         $0.000879     $0.000879        -0.000000
PASS
```

For each model it runs `arena run --preflight`: the same Pi launch, extension and cost ledger as a real run, with a one-turn instruction instead of the packet and no Lean. It then looks up each response on OpenRouter (`/api/v1/generation`) and compares the billed cost with the harness's own ledger. It passes when they agree within 10% or $0.0002. It fails with the reason if the key is missing (`set OPENROUTER_API_KEY in .env`), rejected (HTTP 401) or out of credit (HTTP 402).

How the key reaches Pi: `arena` reads `.env` into its environment, and Pi inherits that environment. Our Pi extension registers the OpenRouter provider with `apiKey: "$OPENROUTER_API_KEY"` (built from `models.yaml`, `api_key_env`), which Pi resolves from the environment. Nothing is written to Pi's own `auth.json`, and `.pi-agent` needs no setup beyond existing.

## 3. Run

Print the plan first. This spends nothing:

```console
$ uv run arena campaign --dry-run
Plan: 60 rows from benchmark/original/full.jsonl, 1 run each, one at a time
Models: orchestrator GPT-6.1 Sol (OpenAI via OpenRouter), 4 workers DeepSeek V4.1 Flash (DeepSeek via OpenRouter)
Budget: $2.50 per run, at most $150.00 in total
Settings: strategy cards on, code mode sol, all toolchains, Lean workers auto (5 on this machine)
Pi agent dir: .pi-agent   Results: runs/pi-budget/final-<row>-...
Rows: Core.InitsUpdatesComm, Lambda.denote_suffix_irrel, Lambda.denote_Denotes, ... (+57 more)
Machine: 8 CPUs (4 cores), 22.7 GB memory available, 89 GB free disk
Suggested: 1 run at a time with 5 Lean workers (the defaults). 2 runs at once need 11+ CPUs and 41+ GB available, so keep --jobs 1
Add `--show-commands` to print the per-run `arena run ...` lines.
```

The `Machine` and `Suggested` lines are read from your machine, so your numbers will differ. The Lean worker count per run is `min(CPUs - 1, (available GB - 5) / 3)`, kept between 2 and 10. It allows 3 GB per worker and keeps 5 GB free (in our runs the median worker used 0.6 GB, and the largest 10.7 GB). Each run also opens one background worker per extra toolchain of its row. The dry run suggests `--jobs 2` only when both runs still get 5 Lean workers each; with fewer, the orchestrator and its helpers wait for each other's compiles, so run one row at a time.

Then run it. With no flags this is the configuration of our submission:

```console
$ uv run arena campaign
# One line per event, each prefixed with the date and time. For every row:
packet 1/60 Core.InitsUpdatesComm: certified in 0s (39,494 chars)
start  final-Core.InitsUpdatesComm-gpt-6.1-sol-or-r1 (row Core.InitsUpdatesComm, lane default)
# ... the run works; nothing is printed until it ends (watch it on the dashboard, below) ...
cleanup final-Core.InitsUpdatesComm-gpt-6.1-sol-or-r1: reaped 0, closed Lean strata-v4.31.0, MemAvailable 17.3 GB
done   final-Core.InitsUpdatesComm-gpt-6.1-sol-or-r1 (row Core.InitsUpdatesComm, lane default, exit 0): stop reason spend_threshold, spend $2.5318
# ... the next row starts ...
# At the end, one summary line per row:
Campaign final
Core.InitsUpdatesComm gpt-6.1-sol-or runs 1 verified 1 spend $2.5318
...
```

The example lines are from our own campaign log, with the run id changed to the default prefix. `done ... exit 0: stop reason spend_threshold` is a run that spent its $2.50. A run whose packet is not cached prints `building` first and takes a few minutes before `certified`. A row whose Lean session cannot start is skipped with `skipped <run-id>: Lean unhealthy, no model spend; continuing with the next row`.

What the defaults mean:

- all 60 rows of the benchmark named in `pyproject.toml` (`benchmark/original/full.jsonl`), one run each, one row at a time
- profile `openrouter`, $2.50 spend limit per run, thinking `high`
- strategy cards (`agent-text/cards.json`), code mode `sol` (a sandboxed `run` tool for the orchestrator), all toolchains (each new best is compiled on every toolchain of its row during the run)
- Lean workers sized to the CPUs and free memory (rule above); run ids start with `final`

Options:

- `--resume` continues a stopped campaign. See [Resume a stopped campaign](#resume-a-stopped-campaign).
- `--benchmark PATH.jsonl` runs another JSONL file. `--rows a,b` runs only the named rows.
- `--lean-workers N` sets the number of Lean workers. `--jobs N` runs N rows at once.
- `--limit-usd`, `--no-cards`, `--code-mode off` and `--no-all-toolchains` change the configuration. `uv run arena campaign --help` lists the rest.

Each run stops when its summed list-price spend, orchestrator and workers together, reaches $2.50. The limit is checked after each call, so a run can pass it by the cost of its last call. Measured here, each $1.00 of spend took 10 to 50 minutes of wall time, depending on the row's Lean header cost.

Each run writes its record to `runs/pi-budget/<run-id>/`: `result.json` (stop reason, spend, best proof), `cost.json`, the call ledger, and the candidate graph.

### Resume a stopped campaign

Use this only if the campaign stopped before all 60 rows were done: Ctrl+C, a crash, a reboot, or a provider error that ended a run early. Run the same command with `--resume` and nothing else. You do not need run ids.

Check what it will do first. This spends nothing:

```console
$ uv run arena campaign --resume --dry-run
# Our real output for a campaign stopped part-way (--prefix p16d):
resume p16d: 3 stopped runs to resume, 48 rows to start, 9 rows already done
Plan: 51 runs (3 resumed), one at a time
...
```

Then resume:

```console
$ uv run arena campaign --resume
```

For each of the 60 rows it finds the row's run with the campaign prefix (`final` by default) and does one of three things:

- **Already done:** the run spent its $2.50. The row is skipped.
- **Stopped:** the run ended before its $2.50. It is resumed with the same run id: same proofs, same candidate graph, and its spend so far counts against the same $2.50 limit. If a row has more than one stopped run, the one that spent most is resumed.
- **Not started:** the row gets a fresh run.

Before each resumed run starts, `--resume` repairs the states that used to stop a resume, and logs each repair to `runs/pi-budget/<run-id>/repairs.jsonl`:

- a lower `--limit-usd` than the run was started with: the run keeps its original limit
- the skill text changed since the run started: the run's recorded skill hash is updated (the old `run-config.json` is backed up)
- a worker that was being spawned when the campaign stopped: it is marked as never spawned
- tool calls left marked in flight, and trace rows whose request id disagrees with the cost ledger

A run that still cannot resume after these repairs is skipped with its reason, and the campaign goes on to the next row. It never stops the campaign. If a run is skipped, send us the reason line; the other rows are not affected.

`--resume` can be run any number of times; each time it picks up whatever is still left. If you started the campaign with `--prefix NAME`, pass the same `--prefix NAME` to `--resume`. To resume only some runs, name their run ids: `uv run arena campaign --resume RUN_ID [RUN_ID ...]`.

### Watch the runs (optional)

In a second terminal, while the campaign runs:

```console
$ uv run arena-dashboard serve --match 'final-*'
Arena graph hub: http://127.0.0.1:8765/ (1 run(s) now); press Ctrl+C to stop
```

Open the URL in a browser. The hub lists every run whose id matches the pattern and is re-scanned on each page load, so new runs appear as the campaign starts them. Each run's page shows its spend, its best score, the candidate graph and each node's proof. `--port N` picks another port. The dashboard only reads the run directories.

## 4. Build the submission

```console
$ uv run arena submit
# Our real run of the same command on six of our runs (--prefix fullh):
submit: 6 runs with prefix fullh-
FTheory.SU5.ChargeSpectrum.isPhenoClosedQ10_viableCharges: cold-checking n30
...
FTheory.SU5.ChargeSpectrum.isPhenoClosedQ10_viableCharges: v4.34.1 pass v4.34.0 pass
...
/path/to/lean-refactor-pi/runs/submission/readme-demo
```

`arena submit` finds the campaign's runs by their prefix (`final` by default, `--prefix` for another), picks each row's best verified proof and compiles it from scratch at every Lean version the row lists. With the defaults it prints `submit: 60 runs with prefix final-` and writes `runs/submission/final/`. It writes `runs/submission/final/`:

- `proofs.jsonl`: one `{"name": ..., "proof": ...}` per row. This is the file to upload.
- `provenance.json`: for each row, the run, candidate, models, proof sha256, cold checks and every charged API call.
- `MANIFEST.md` and `manifest.json`: what was selected and each row's local score.

The per-problem spend table:

```console
$ uv run arena submit budget-table
/path/to/lean-refactor-pi/runs/submission/final/budget.md
/path/to/lean-refactor-pi/runs/submission/final/budget.tex
```

`budget.md` starts like this (our own output for five rows):

```console
| Problem | Spend (USD) |
| --- | ---: |
| FTheory.SU5.ChargeSpectrum.containsPhenoCompletionsOfMinimallyAllows_viableCompletions | 0.2223 |
| FTheory.SU5.ChargeSpectrum.isPhenoClosedQ10_viableCharges | 0.4860 |
...
| **Total** | 5.6479 |
| **Mean per problem** | 1.1296 |
| **Maximum per problem** | 2.5144 |
```

## What a run starts from: packets, indexes and cards

Each run starts with three prepared inputs. None of them holds a proof from an earlier run; they are built from the benchmark row, its Lean project and the reference proof only.

### Packet

**What it is.** A text of at most 40,000 characters that describes one benchmark row. It is the orchestrator's first message. It has these sections, in this order:

- the task and the scoring rule, with this row's numbers: reference tokens, reference heartbeats, and what one token is worth in heartbeats
- the Lean version and the scope at the theorem (namespace, `open`, `variable`)
- the reference proof, with a price per step
- the heartbeat profile: the heartbeats each line of the reference proof costs, and how many are not tied to any line
- the goal state before each step of the reference proof
- the declarations the proof uses, project definitions, and earlier declarations of the same file, with their types
- a ranked list of imported declarations

The packet states facts about the row and contains no proof or hint for it. Its only general advice is two fixed paragraphs, how to search and how the team works, which are the same for every row. The code that builds it has nothing specific to any theorem.

**How it is made.** Before the first run of a row, Lean elaborates the reference proof in the row's pinned project, with two small Lean commands from `arena/lean/`. One records the goals and constants (the *context*). The other measures the heartbeats of each tactic (the *profile*) and of the statement alone with `sorry` (the *floor*). The results are cached in `runs/cache/context/`, `runs/cache/profile/` and `runs/cache/floor.json`. The packet text is then built from these caches and the templates in `agent-text/packet/`. The campaign certifies the packet before it spends anything: the Lean version, source, dependency and reference-proof sections must be present. You see this in the log:

```console
packet 1/60 Core.InitsUpdatesComm: certified in 0s (39,494 chars)
```

`./scripts/setup.sh` downloads our caches for all 60 rows (`benchmark/derived/packet-cache.txt`), so certifying takes seconds. Without them a row's first packet takes a few minutes of Lean. All runs of a row get the same packet; each run records its sha256.

**How it is used.** The orchestrator (Sol) gets the whole packet as its first message. The helper workers (DeepSeek) do not get it. Each helper gets a smaller packet for its own job: the task, the part of the proof it was given (a step range, a hole, or the whole proof), the goals and step prices of that part, and, with cards on, up to 3 cards for its costliest step. Every run keeps its packet in `runs/pi-budget/<run-id>/packet.txt`.

### Search index

**What it is.** One SQLite file per row that lists every declaration visible from the theorem's imports, in Mathlib and the row's project: name, kind, type, module and source location. Rows with the same project, Lean version and imports share a file, so 60 rows need 52 files (about 18 GB).

**How it is made.** `uv run arena index build ROW` runs a Lean command (`arena/lean/index.lean`) that walks the environment and the `.olean` files, then loads the result into SQLite. Building all 52 takes a long time, so `./scripts/setup.sh` downloads our files instead and keeps each one only if its sha256 matches `benchmark/derived/index-sha256.txt`. The campaign does not start a row whose index is missing.

**How it is used.** Both the orchestrator and the helpers have a `search` tool. It looks up declarations by name, by type or by text in this index, and never starts Lean. A hit can be opened with the `read` tool. Without the index, `search` returns nothing, and the models must guess lemma names and pay a compile to check each guess.

### Strategy cards

**What they are.** `agent-text/cards.json` has 20 cards. Each card describes one rewrite move: the code it applies to (regular expressions over a proof step), when to use it, how, a before and after example, and the effect we measured on tokens and heartbeats. The cards are general Lean refactoring moves. They do not contain benchmark theorems or proofs.

**How they are made.** The deck comes from our development runs, which include runs on rows of this benchmark. `experiments/strategy-bank/mine_moves.py` counted which kinds of edits (a parent proof and its improved child) lowered cost across those runs. We wrote one card for each kind of edit that helped, with its own small example instead of benchmark code, and compiled every example (`verify_cards.py`). A leak check (`leak_check.py`) rejected any benchmark identifier or any 25-character piece of a benchmark proof; it was written for the 15 warm-up rows. The last update, on Nov 3, added two cards and some caveats from reviews of rows that improved in our runs. The cards name techniques only. They contain no benchmark theorem names, statements or proof text, and no proof found in a run. The deck started at 78 cards and was cut to 20. `docs/PLAN-cards-deck.md` describes the cut.

**How they are used.** Cards are on in `arena campaign`; `--no-cards` turns them off. With cards on:

- Both roles have a `patterns` tool. Given a proof step, it returns up to 3 cards that match that step. Cards are ranked by how many of their patterns match, then by tactic and goal tags, then by confidence. A card is not shown twice to the same actor.
- Each helper's first packet includes up to 3 cards for its costliest step.
- The orchestrator's first message gets one paragraph that says the tool exists. It gets no cards up front.

Cards are never applied automatically. A model reads a card and decides whether to write the rewrite.

**Running without cards.** Cards are optional. If you would rather judge the harness without them, run the same campaign with `--no-cards`:

```console
$ uv run arena campaign --no-cards --dry-run
...
Settings: strategy cards off, code mode sol, all toolchains, Lean workers auto (5 on this machine)
...
```

Everything else stays the same: the packet, the search index, the models, the budget and the scoring. The `patterns` tool is not registered, the helpers' packets carry no cards, and the orchestrator's first message drops the paragraph about them.

## Track, models and budget

| Role | Model | OpenRouter id | Endpoint |
| --- | --- | --- | --- |
| Orchestrator | GPT-6.1 Sol | `openai/gpt-6.1-sol` | OpenAI only, no fallbacks |
| Workers (4) | DeepSeek V4.1 Flash | `deepseek/deepseek-v4.1-flash-1017` | DeepSeek only, no fallbacks |

- Every model call goes through OpenRouter (`--profile openrouter` in `models.yaml`). No other model is called: no embedding model, reranker or judge.
- A run stops at **$2.50** of list-price spend (`spend_limit_usd` in `models.yaml`). The track cap is $3.00 per problem.

## Pinned environment

| What | Pin | Where |
| --- | --- | --- |
| Python packages | exact versions | `uv.lock` |
| Pi coding agent | 1.4.0 | `pyproject.toml` `[tool.arena.pins]`, checked by `arena doctor` |
| Organizer files | arena-space `da5f6508`, lean-refactor `a2372caa`, each file by sha256 | `pyproject.toml`, fetched by `arena fetch-official` |
| Benchmark file (60 final rows) | sha256 `d53690b0…` | `benchmark/SHA256SUMS`, path in `pyproject.toml` `[tool.arena] benchmark` |
| Lean projects and toolchains | one git commit per project and Lean version | `benchmark/derived/workspaces.tsv` |
| Model ids, endpoints and prices | per model | `models.yaml` |

## Check the harness without spending

```console
$ uv run pytest -m "not slow" -q -p no:cacheprovider
```

The fast suite runs in under a minute and needs the workspaces from step 2. [Your first run](docs/tutorial/first-run.md) runs the harness end to end against a scripted fake model, with no API calls.

## More

- [`docs/`](docs/) holds the tutorial, how-to guides, reference and explanation pages. [Architecture](docs/explanation/architecture.md) is the place to start reading the code.
- [`addons/README.md`](addons/README.md) lists the optional operator tools (dashboard, account lanes and others). A reproduction needs none of them.

## What we submitted

Submission `20261103T164924783056Z-0b9de821`: scores, tokens and heartbeats are the official per-row results. Costs are each run's `cost.json` spend. The 13 warm-up rows (`benchmark/original/warmup.jsonl`) are costed at $0.50 for the 3 Putnam rows, like the full Putnam rows, and $2.50 for the other 10. The FTheory `containsPhenoCompletions…` row kept the reference proof; its cost is what its runs spent.

### Summary

| Metric | Value |
|---|---|
| Combined official score | 81.55% |
| Rows | 60 |
| Total cost | $102.55 |
| Mean cost per problem | $1.71 |
| Max cost per problem | $2.53 (Lambda.denote_suffix_irrel) |
| Mean token reduction | 68.32% |
| Mean heartbeat reduction | 76.32% |
| Warm-up rows (Putnam $0.50, others $2.50) | 13 |

### Rows (sorted by score, descending)

| Row | Project | Score % | Tokens (ours / ref) | Heartbeats (ours / ref) | Cost $ | Origin |
|---|---|---:|---:|---:|---:|---|
| putnam_1964_b2 | putnambench | 99.11 | 32 / 1754 | 1131 / 134499 | 0.50 | warm-up |
| putnam_1970_b5 | putnambench | 97.51 | 136 / 2134 | 3211 / 288949 | 0.51 | full: full-putnam_1970_b5-gpt-6.1-sol-r1 |
| putnam_2007_a1 | putnambench | 96.44 | 500 / 5464 | 8069 / 528139 | 0.52 | full: full-putnam_2007_a1-gpt-6.1-sol-r1 |
| putnam_1964_a4 | putnambench | 96.39 | 147 / 1769 | 2810 / 111476 | 0.50 | warm-up |
| putnam_2019_a1 | putnambench | 96.24 | 250 / 2381 | 24987 / 3223854 | 0.50 | full: full-putnam_2019_a1-gpt-6.1-sol-r1 |
| inv_convex | QuantumInfo | 95.66 | 100 / 1025 | 6921 / 212771 | 0.36 | full: full-HermitianMat.inv_convex-gpt-6 |
| putnam_1995_a3 | putnambench | 95.66 | 220 / 4085 | 1079 / 14130 | 0.50 | warm-up |
| denote_replaceMetadata | Strata | 94.61 | 42 / 938 | 820 / 7016 | 0.50 | full: full-Lambda.denote_replaceMetadata |
| putnam_1968_a1 | putnambench | 94.57 | 64 / 1084 | 6264 / 60256 | 0.50 | full: full-putnam_1968_a1-gpt-6.1-sol-r1 |
| putnam_1988_a2 | putnambench | 94.34 | 177 / 2162 | 5110 / 58092 | 0.50 | full: full-putnam_1988_a2-gpt-6.1-sol-r1 |
| fold_advances_evaluation_poly | ArkLib | 94.04 | 124 / 1906 | 5152 / 45273 | 2.50 | warm-up |
| putnam_2001_b1 | putnambench | 93.78 | 276 / 3178 | 5021 / 50246 | 0.50 | full: full-putnam_2001_b1-gpt-6.1-sol-r1 |
| putnam_1991_b1 | putnambench | 92.91 | 591 / 3313 | 11726 / 342800 | 0.51 | full: full-putnam_1991_b1-gpt-6.1-sol-r1 |
| fiberwise_dist_lt_imp_dist_lt_unique_decoding_radius | ArkLib | 92.21 | 162 / 1463 | 1924 / 15645 | 2.50 | warm-up |
| fundamental_theorem_of_variational_calculus' | Physlib | 91.53 | 112 / 851 | 1246 / 10163 | 2.50 | warm-up |
| progress | Cslib | 91.46 | 71 / 408 | 4912 / 59698 | 2.50 | warm-up |
| dir_close_of_many_close_pts | ArkLib | 91.21 | 949 / 5128 | 8329 / 105861 | 1.01 | p9 overnight resume: full-ProximityToRS.dir_close_of_ma |
| master_lemma | ArkLib | 90.73 | 146 / 546 | 2004 / 189939 | 2.01 | p9 addendum: unsubmitted run bests (compatfix scan): full-Combine.master_lemma-gpt-6.1- |
| interleaved_affine_gaps_imply_tensor_gaps | ArkLib | 90.60 | 128 / 1353 | 1298 / 6925 | 2.50 | warm-up |
| erlv_case12_other_d1_bone_impossible | LeanPool | 89.66 | 544 / 2030 | 2069 / 49121 | 2.00 | p10-p16 (Nov 3): fullf-LeanPool.Erdos132ConvexK3.er |
| cechCount | LeanPool | 89.41 | 252 / 911 | 6490 / 157353 | 2.00 | p10-p16 (Nov 3): fullc-RS.cechCount-gpt-6.1-sol-r1 |
| InitsUpdatesComm | Strata | 88.98 | 64 / 224 | 180 / 4021 | 2.50 | warm-up |
| bisimilarity_congr_choice | Cslib | 88.46 | 68 / 251 | 291 / 3871 | 2.50 | warm-up |
| callOfLFunc_eraseMetadata_congr | Strata | 88.03 | 87 / 291 | 1276 / 21250 | 1.01 | full: full-Lambda.callOfLFunc_eraseMetad |
| liftBVars_typeCheck | Strata | 87.27 | 34 / 209 | 3849 / 17566 | 1.01 | p9 overnight resume: full-Lambda.liftBVars_typeCheck-gp |
| time_deriv_time_deriv_electricField_of_isExtrema | Physlib | 86.97 | 287 / 1372 | 4272 / 23499 | 2.50 | warm-up |
| typeCheck_to_HasTypeA | Strata | 86.71 | 46 / 429 | 2066 / 7091 | 2.00 | p10-p16 (Nov 3): full-Lambda.LExpr.typeCheck_to_Has |
| nonUniform_step | Cslib | 86.23 | 148 / 368 | 359 / 32853 | 2.02 | p9 addendum: unsubmitted run bests (compatfix scan): full-Cslib.FLP.OnePseudoConsensus. |
| cauchyBinet | QuantumInfo | 85.34 | 454 / 1200 | 8803 / 143422 | 1.02 | fulli (fresh, $1): fulli-cauchyBinet-gpt-6.1-sol-r1 |
| ι_timeOrderF_superCommuteF_eq_time | Physlib | 84.77 | 321 / 1217 | 6910 / 35785 | 2.50 | warm-up |
| RS_exists_nonzero_kernelVec_of_det_eq_zero_natDegree_le_one | ArkLib | 84.67 | 863 / 2122 | 8684 / 163606 | 1.00 | p9 overnight resume: full-ProximityGap.RS_exists_nonzer |
| ps_coprime_case_constant | ArkLib | 84.62 | 428 / 1105 | 2798 / 37691 | 2.01 | p9 addendum: unsubmitted run bests (compatfix scan): full-ps_coprime_case_constant-gpt- |
| schemaTruthStage_imp | LeanPool | 84.61 | 256 / 746 | 23025 / 194117 | 2.01 | p9 addendum: unsubmitted run bests (compatfix scan): fullc-FirstOrder.Language.schemaTr |
| step1_double | LeanPool | 83.28 | 606 / 2315 | 3081 / 12847 | 2.00 | p9 addendum: unsubmitted run bests (compatfix scan): fullc-ZetaZeros.step1_double-gpt-6 |
| reduction_perfectCompleteness | ArkLib | 82.81 | 459 / 1426 | 8573 / 44263 | 2.06 | p10-p16 (Nov 3): p13d-Sumcheck.Spec.SingleRound.Sim |
| matsumoto_reduced_aux | LeanPool | 81.91 | 516 / 1699 | 726 / 3038 | 2.02 | p10-p16 (Nov 3): fullf-CoxeterSystem.matsumoto_redu |
| parallelReduction_diamond | Cslib | 81.18 | 130 / 407 | 339 / 1382 | 2.50 | warm-up |
| insertZero_nonadjacent_disjoint | LeanPool | 80.06 | 567 / 1509 | 1327 / 5964 | 2.00 | p9 addendum: unsubmitted run bests (compatfix scan): fullc-LeanEval.Topology.Classifica |
| subset_inp | Cslib | 79.48 | 214 / 364 | 812 / 29322 | 1.01 | p9 overnight resume: full-Cslib.FLP.CanReachVia.subset_ |
| exists_chartMatchingControlOn_of_metricSpace | LeanPool | 79.46 | 635 / 1645 | 2584 / 11221 | 2.33 | p10-p16 (Nov 3): fullc-LeanEval.Topology.Classifica |
| denote_Denotes | Strata | 79.41 | 335 / 931 | 2815 / 10911 | 2.00 | p9 overnight resume: full-Lambda.denote_Denotes-gpt-6.1 |
| transportedIntegral_continuousOn | LeanPool | 78.20 | 784 / 2413 | 3192 / 9703 | 1.93 | p9 addendum: unsubmitted run bests (compatfix scan): fullg-Vlasov.transportedIntegral_c |
| RS_jointAgreement_of_goodCoeffs_card_gt | ArkLib | 77.27 | 1977 / 5538 | 19788 / 60926 | 2.51 | p10-p16 (Nov 3): full-ProximityGap.RS_jointAgreemen |
| buchiFamily_saturation | Cslib | 76.74 | 377 / 623 | 5279 / 56897 | 2.52 | p10-p16 (Nov 3): full-Cslib.Automata.NA.Buchi.buchi |
| pauliContrDown_mul_pauliContr_mul_pauliContrDown | Physlib | 74.32 | 46 / 181 | 109627 / 212288 | 2.51 | p9 addendum: unsubmitted run bests (compatfix scan): fullh-PauliMatrix.pauliContrDown_m |
| denote_ext | Strata | 73.04 | 275 / 1200 | 2566 / 4428 | 2.01 | p10-p16 (Nov 3): p13d-Lambda.denote_ext-gpt-6.1-sol |
| of_consensus | Cslib | 72.90 | 241 / 433 | 2968 / 11578 | 2.50 | p10-p16 (Nov 3): fulli-Cslib.FLP.PseudoConsensus.of |
| johnson_bound_alphabet_free | ArkLib | 70.96 | 1554 / 2440 | 19711 / 84181 | 2.00 | p9 addendum: unsubmitted run bests (compatfix scan): full-JohnsonBound.johnson_bound_al |
| callOfLFunc_constr_disjoint_denote | Strata | 70.62 | 475 / 968 | 2703 / 6921 | 2.51 | p9 overnight resume: full-Lambda.callOfLFunc_constr_dis |
| parallel_diamond | Cslib | 69.73 | 387 / 519 | 1385 / 8529 | 2.50 | p10-p16 (Nov 3): fulli-Cslib.LambdaCalculus.Locally |
| pauliContr_mul_pauliContrDown_mul_pauliContr | Physlib | 69.69 | 48 / 183 | 88287 / 136440 | 2.00 | p10-p16 (Nov 3): fullh-PauliMatrix.pauliContr_mul_p |
| preservation | Cslib | 69.50 | 305 / 391 | 5144 / 38105 | 2.50 | p10-p16 (Nov 3): fulli-Cslib.LambdaCalculus.Locally |
| flatten_execution | Cslib | 68.39 | 195 / 312 | 8918 / 27587 | 2.53 | p10-p16 (Nov 3): full-Cslib.LTS.OmegaExecution.flat |
| liftBVars_denote | Strata | 66.96 | 522 / 972 | 3869 / 8516 | 2.01 | p10-p16 (Nov 3): full-Lambda.liftBVars_denote-gpt-6 |
| holomorphic_constant_rank | LeanPool | 63.33 | 774 / 1756 | 35031 / 53125 | 2.50 | p10-p16 (Nov 3): fullg-LocalComplexGeometry.holomor |
| dfsNode_dom | LeanPool | 61.72 | 1908 / 2879 | 2000 / 4119 | 2.50 | p10-p16 (Nov 3): fullg-IsoGraph.Canon.dfsNode_dom-g |
| denote_suffix_irrel | Strata | 57.58 | 481 / 904 | 2981 / 4025 | 2.53 | p9 overnight resume: full-Lambda.denote_suffix_irrel-gp |
| isPhenoClosedQ10_viableCharges | Physlib | 43.34 | 6 / 12 | 94927 / 79112 | 0.27 | full: full-FTheory.SU5.ChargeSpectrum.is |
| isPhenoClosedQ5_viableCharges | Physlib | 42.89 | 6 / 12 | 89848 / 74045 | 0.53 | full: full-FTheory.SU5.ChargeSpectrum.is |
| containsPhenoCompletionsOfMinimallyAllows_viableCompletions | Physlib | 33.33 | 4 / 4 | 64055 / 64055 | 0.72 | reference proof kept (runs found no shorter proof) |

Full names for rows where the short name was ambiguous are shown in the Row column. Warm-up rows are origin `warm-up`.
