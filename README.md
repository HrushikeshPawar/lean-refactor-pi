# Lean Refactor Arena harness

This harness lets LLM agents shorten Lean 4 proofs for the Lean Refactor Arena competition (closed-source LLM track). For each benchmark row, an orchestrator model (GPT-6.1 Sol) leads four worker agents (DeepSeek V4.1 Flash) inside the Pi coding agent, with a Lean checker and a spend meter. The harness measures. The agents refactor. `arena submit` then collects the best verified proof per row into `proofs.jsonl`, the file the competition accepts.

Every run starts from the benchmark's reference proof. Nothing is seeded from earlier runs or submissions.

## Quick start

On a fresh Linux box with `git`, `uv`, Node.js, `elan` and Pi 1.4.0 installed (see [Requirements](#requirements)):

```sh
./scripts/setup.sh          # Python env, organizer files, search indexes, Lean workspaces, checks
$EDITOR .env                # set OPENROUTER_API_KEY
ROWS=$(uv run python -c "import json,tomllib; b=tomllib.load(open('pyproject.toml','rb'))['tool']['arena']['benchmark']; print(','.join(json.loads(l)['name'] for l in open(b) if l.strip()))")
uv run arena campaign --prefix final --profile openrouter --agent-dir .pi-agent \
  --rows "$ROWS" --replicates 1 --cards --code-mode sol
uv run arena submit --name final --runs RUN_ID_1 RUN_ID_2 ...   # one run id per row, 60 in all
```

`runs/submission/final/proofs.jsonl` is the regenerated JSONL. The numbered steps below do the same thing one command at a time.

## Track, models and budget

| Role | Model | OpenRouter id | Endpoint |
| --- | --- | --- | --- |
| Orchestrator | GPT-6.1 Sol | `openai/gpt-6.1-sol` | OpenAI only, no fallbacks |
| Workers (4) | DeepSeek V4.1 Flash | `deepseek/deepseek-v4.1-flash-1017` | DeepSeek only, no fallbacks |

- Every model call goes through OpenRouter (`--profile openrouter` in `models.yaml`). No other model is called: no embedding model, reranker or judge.
- Each row's run stops when its summed list-price spend, orchestrator and workers together, reaches **$2.50** (`spend_limit_usd` in `models.yaml`). The track cap is $3.00 per problem. A run cannot ask for more than $2.50.
- `arena submit budget-table` writes the per-problem spend table (total, mean, maximum) for the report.

## Pinned environment

| What | Pin | Where |
| --- | --- | --- |
| Python packages | exact versions | `uv.lock` |
| Pi coding agent | 1.4.0 | `pyproject.toml` `[tool.arena.pins]`, checked by `arena doctor` |
| Organizer files (grader, token counter, benchmark, heartbeats) | arena-space `da5f6508`, lean-refactor `a2372caa`, each file by sha256 | `pyproject.toml`, fetched by `arena fetch-official` |
| Benchmark file (60 final rows) | sha256 `d53690b0…` | `benchmark/SHA256SUMS`, path in `pyproject.toml` `[tool.arena] benchmark` |
| Lean projects and toolchains | one git commit per project and Lean version | `benchmark/derived/workspaces.tsv`; each workspace's `lean-toolchain` at that commit picks the toolchain |
| Model ids, endpoints and prices | per model | `models.yaml` |

## Requirements

- Linux, about 30 GB of RAM for three runs at once, and at least 150 GB of free disk. The 17 Lean workspaces (project and version pairs) of the 60 rows take about 75 GB here.
- `git`, `curl`, [`uv`](https://docs.astral.sh/uv/), Node.js 22.19 or newer, and [`elan`](https://github.com/leanprover/elan). Provisioning installs each Lean toolchain a row needs. The zip contains no Lean environments: `scripts/setup.sh` clones and builds them.
- Pi coding agent 1.4.0 on `PATH` as `pi`, package `@earendil-works/pi-coding-agent`. Install it with `npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.4.0` (or the installer at `https://pi.dev/install.sh`, then `pi update` to 1.4.0 if it installed another version). Check with `pi --version`, which prints `1.4.0`. The Pi extension in `packages/arena-pi` needs no `npm ci`: Pi loads it directly with its own bundled modules.
- An OpenRouter API key with the account's paid-training privacy setting allowed (the DeepSeek endpoint requires it).
- Optional: the `hf` CLI (`pip install huggingface_hub`), which `setup.sh` uses for the index download. Without it, `curl` does the same.

## Reproduce the submission

Run every command from the repository root. `./scripts/setup.sh` runs steps 1, 2, 4 (partly), 5, 6 and the key file of step 3 for you; the steps below show what each does. Paths, free-disk numbers and timings in the outputs differ by machine.

### 1. Install the Python environment

```sh
uv sync
```

```
Resolved 26 packages in 1ms
Checked 25 packages in 0.42ms
```

On a fresh clone uv prints `Installed …` lines instead of `Checked`.

### 2. Fetch and verify the organizer files

```sh
uv run arena fetch-official
```

```
arena-space @ da5f65085398d1d0ca7838fd56da3a9ec778af42
  ok       app.py 5beb19d4575c90eef15e2c2a61a8ae0bc88cd16ca7b94659ae95848c2d85b9ec
  ok       benchmark.py d7ce5863f9439ce7b4d3c0740b7609c8600770455278904a3a6cb6f3ea137344
  ok       leaderboard.py 04475298b1058d74f945d07706f33c889926c40442eb388a828f5a30394f8e84
  ok       benchmark_data_warmup.jsonl 6209680cf00cde0765b77b24834cd72c64dd585b2f7e3f2a58209980ab59a804
  ok       benchmark_heartbeats.jsonl f342873a128281f858b9514ca4f3079dac8703515ff8a5510d5edffeecc0b6cb
  ok       release.py ca9c00134c331a7af21dfc2d89ae3464ecdfbb144b0cec181b09952db18fd8a2
lean-refactor @ a2372caad69ab61a42a0e997106b87e00d9d7d65
  ok       lean_refactor/cc_agent/tools/check_proof.py 6cc3f27a64fda5847b8a8101ae071ee11f6388ba9762bc9732ef849015f2d60c
  ok       lean_refactor/cc_agent/tools/heartbeat.py 2a0bd3e501f4626e18072aa66d75c1c0c8bdc5f36bfff73eca725452ff09a263
```

A second fetch adds `(already present)` to each line.

### 3. Add the API key

```sh
cp .env.example .env
```

Set `OPENROUTER_API_KEY=` in `.env`. `arena run` loads it. The Langfuse keys are optional and unused by default.

### 4. Check the setup

```sh
uv run arena doctor
```

Every row of the table it prints must show `ok` (pins, vendor files, benchmark hash, token counter, price table, measure versions).

### 5. Select the benchmark

The repository already points at the 60-row final benchmark, `benchmark/original/full.jsonl` (sha256 `d53690b0…`, listed in `benchmark/SHA256SUMS`), and `benchmark/derived/workspaces.tsv` lists every Lean project, version and commit the rows need. Runs read the reference heartbeat denominators from `benchmark/derived/official-reference-final.json`. Check the file:

```sh
uv run arena bench check
```

Each row prints `ok <row name>`, and the last line should be `GO: 60 rows, 17 versions needed, ...`. Before provisioning, the last line lists the missing versions and the disk they need. `GO` must be printed after step 6. (This README assumes the `bench check` heartbeat-denominator fix from the final harness commit.)

### 6. Fetch the search indexes and build the Lean workspaces

Each row's search index (a SQLite file, 52 for the 60 rows) is built from its workspace. We publish the finished files at <https://huggingface.co/datasets/Hrushi/lean-refactor-arena-indexes>, with their checksums in `benchmark/derived/index-sha256.txt`. `scripts/setup.sh` downloads them into `runs/cache/index/`, verifies each checksum and deletes any file that does not match, so provisioning rebuilds it. Skip the download with `./scripts/setup.sh --skip-indexes`, and provisioning builds every index itself.

```sh
uv run arena provision --primary
uv run arena provision --rest
```

`--primary` clones and builds the Lean version each row is scored on, so runs can start. `--rest` builds the other versions, which `arena submit` needs for its cold checks. Time depends on the number of distinct project and Lean version pairs, not on the number of rows: rows that share a project at the same commit share one workspace. Each pair is a clone, a Mathlib cache download and a `lake build` of the modules the rows need. Measured here, one pair took 5 to 50 minutes (cslib about 5 to 15, arklib and physlib up to 50). `--dry-run` prints the plan first.

Check that every index exists. A run whose index is missing gets empty search results without an error, so do not skip this:

- Rerun both provision commands until no line starts with `index FAILED`. Provisioning is idempotent and only redoes what is missing.
- Then `ls runs/cache/index/*.sqlite | wc -l` should print `52` (more if you also built indexes for other versions), and `sha256sum -c benchmark/derived/index-sha256.txt` run inside `runs/cache/index/` should print `OK` for every line. A rebuilt index may differ byte for byte from ours and that is fine: only existence matters.

### 7. Run every row

Pi needs an agent directory. With OpenRouter it can be empty, because the key comes from `.env`.

```sh
mkdir -p .pi-agent
ROWS=$(uv run python -c "import json,tomllib; b=tomllib.load(open('pyproject.toml','rb'))['tool']['arena']['benchmark']; print(','.join(json.loads(l)['name'] for l in open(b) if l.strip()))")
uv run arena campaign --prefix final --profile openrouter --agent-dir .pi-agent \
  --rows "$ROWS" --replicates 1 --cards --code-mode sol
```

`--cards` shows the agents general strategy cards (`agent-text/cards.json`). `--code-mode sol` gives the orchestrator a sandboxed `run` tool for scripted edits. `--all-toolchains` makes each run lease, warm and compile every provisioned toolchain of its row and check each new best on all of them during the run, instead of the measurement version alone with `arena submit` checking the rest. Use it only on a machine with spare RAM and CPU: every extra toolchain adds a Mathlib-sized Lean process. It is recorded in `run-config.json`, so a resume keeps it. Add `--dry-run` to print the plan without spending:

```
profile openrouter: orchestrator gpt-6.1-sol-or, worker deepseek-v4.1-flash-or
60 runs (60 rows x 1 replicates, profile openrouter, 1 lane(s) at a time); limit $2.5 each; planned spend $150.00
lanes:
  default -> .pi-agent
lane default:
  arena run --profile openrouter --theorem <row name> --run-id final-<row name>-gpt-6.1-sol-or-r1 --limit-usd 2.5 --thinking high --cards --code-mode sol --agent-dir .pi-agent
  ...
```

Measured here, each $1.00 of a run's spend took 10 to 50 minutes of wall time, depending on the row's Lean header cost. `--jobs 3` runs three rows at a time on one machine. When a run ends, the campaign prints a line such as:

```
12:06:37 done   final-<row name>-gpt-6.1-sol-or-r1 (row <row name>, lane default, exit 0): stop reason spend_threshold, spend $2.5053
```

and a summary table of rows, verified runs and spend at the end. A run's own log ends like this (shown for a $0.10 limit, from the offline run in [Your first run](docs/tutorial/first-run.md)):

```
Core.InitsUpdatesComm: stop spend_threshold
Spent $0.100200 of the $0.10 limit
Submission: none (the original proof stands)
Spend overshot the $0.1 limit by $0.000200 on the last call
```

The limit is checked after each call, so a run can pass it by the cost of its last call (half a cent on the trial runs above). Each run writes its record to `runs/pi-budget/<run-id>/`: `result.json` (stop reason, spend, best proof), `cost.json`, the call ledger, and the candidate graph. A run interrupted by a crash continues with `uv run arena campaign --prefix final --agent-dir .pi-agent --resume RUN_ID ...`.

### 8. Build the submission files

Pass one run per row (60 run ids). The run ids are the ones the campaign printed; `uv run arena submit --help` lists the other options.

```sh
uv run arena submit --name final --runs RUN_ID_1 RUN_ID_2 ...
```

```
<row name>: cold-checking <candidate>
<row name>: v4.33.0-rc2 pass v4.32.0 pass ...
<repo>/runs/submission/final
```

For each row, `arena submit` picks the run's best verified proof and compiles it from scratch at every Lean version the row lists. It writes `runs/submission/final/`:

- `proofs.jsonl`: one `{"name": ..., "proof": ...}` per row. This is the file to upload.
- `provenance.json`: for each row, the run, candidate, models, proof sha256, cold checks and every charged API call.
- `MANIFEST.md` and `manifest.json`: what was selected and each row's local score.

### 9. Write the budget table

```sh
uv run arena submit budget-table --name final
```

This writes `budget.md` and `budget.tex` next to `proofs.jsonl`:

```
| Problem | Spend (USD) |
| --- | ---: |
| <row name> | 2.5053 |
| ... | ... |
| **Total** | ... |
| **Mean per problem** | ... |
| **Maximum per problem** | ... |
```

## Check the harness without spending

```sh
uv run pytest -q -p no:cacheprovider
```

The fast suite runs in under a minute. It needs the workspaces from step 6, and then ends with a line like `1100 passed, 118 skipped`. [Your first run](docs/tutorial/first-run.md) runs the harness end to end against a scripted fake model, with no API calls.

## More

- [`docs/`](docs/) holds the tutorial, how-to guides, reference and explanation pages. [Architecture](docs/explanation/architecture.md) is the place to start reading the code.
- [`addons/README.md`](addons/README.md) lists the optional operator tools (dashboard, Langfuse tracing, account lanes and others). A reproduction needs none of them.
