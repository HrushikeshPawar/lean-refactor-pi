# Lean Refactor Arena harness

This harness lets LLM agents shorten Lean 4 proofs for the Lean Refactor Arena competition (closed-source LLM track). For each benchmark row, an orchestrator model (GPT-6.1 Sol) leads four worker agents (DeepSeek V4.1 Flash) inside the Pi coding agent, with a Lean checker and a spend meter. The harness measures. The agents refactor. `arena submit` then collects the best verified proof per row into `proofs.jsonl`, the file the competition accepts.

Every run starts from the benchmark's reference proof. Nothing is seeded from earlier runs or submissions.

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
| Organizer files (grader, token counter, benchmark, heartbeats) | arena-space `8c9c3905`, lean-refactor `a2372caa`, each file by sha256 | `pyproject.toml`, fetched by `arena fetch-official` |
| Benchmark file | sha256 `6209680c…` | `benchmark/SHA256SUMS`, path in `pyproject.toml` `[tool.arena] benchmark` |
| Lean projects and toolchains | one git commit per project and Lean version | `benchmark/derived/workspaces.tsv`; each workspace's `lean-toolchain` at that commit picks the toolchain |
| Model ids, endpoints and prices | per model | `models.yaml` |

## Requirements

- Linux, about 30 GB of RAM for three runs at once, and at least 150 GB of free disk. The 20 Lean workspaces of the 15 warm-up rows take about 66 GB.
- `git`, [`uv`](https://docs.astral.sh/uv/), Node.js, and [`elan`](https://github.com/leanprover/elan). Provisioning installs each Lean toolchain a row needs.
- Pi 1.4.0 on `PATH` as `pi`. Check with `pi --version`, which prints `1.4.0`.
- An OpenRouter API key with the account's paid-training privacy setting allowed (the DeepSeek endpoint requires it).

## Reproduce the submission

Run every command from the repository root. Paths, free-disk numbers and timings in the outputs below differ by machine.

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
arena-space @ 8c9c3905443976dc62333d2be83f0ef54dd8903e
  ok       app.py 3aa830480dbe0c611bdde0518826409b0cc899a3bdb434ae50392aff8706d78c
  ok       benchmark.py 3374ad5dc51e72c54b0d7629a3506d3750e2780df594eb635359a087d39c2bdc
  ok       leaderboard.py 04475298b1058d74f945d07706f33c889926c40442eb388a828f5a30394f8e84
  ok       benchmark_data_warmup.jsonl 6209680cf00cde0765b77b24834cd72c64dd585b2f7e3f2a58209980ab59a804
  ok       benchmark_heartbeats.jsonl f342873a128281f858b9514ca4f3079dac8703515ff8a5510d5edffeecc0b6cb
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

```
                                  Arena doctor
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Check                  ┃ Status ┃ Detail                                     ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Pins                   │ ok     │ Pi 1.4.0 (pinned 1.4.0)                    │
│ Vendor files           │ ok     │ arena-space: 5 files match 8c9c390;        │
│                        │        │ lean-refactor: 2 files match a2372ca       │
│ Benchmark hash         │ ok     │ 6209680cf00cde0765b77b24834cd72c64dd585b2… │
│                        │        │ (expected                                  │
│                        │        │ 6209680cf00cde0765b77b24834cd72c64dd585b2… │
│ Official token counter │ ok     │ 15 rows match                              │
│ Model price table      │ ok     │ Pi catalog prices match                    │
│ Measure versions       │ ok     │ no overrides                               │
└────────────────────────┴────────┴────────────────────────────────────────────┘
```

Every row must show `ok`.

### 5. Select the benchmark

The repository points at the 15-row warm-up file. For the full benchmark, put the organizers' JSONL under `benchmark/original/`, set its path in `pyproject.toml` under `[tool.arena] benchmark`, and add any new Lean project or version to `benchmark/derived/workspaces.tsv` ([how-to](docs/how-to/add-a-hidden-benchmark.md)). Then check the file:

```sh
uv run arena bench check
```

```
benchmark: <repo>/benchmark/original/warmup.jsonl
ok   CallElimCorrect.substOldPostSubset
ok   CallElimCorrect.extractedOldExprInVars
ok   Core.InitsUpdatesComm
ok   fundamental_theorem_of_variational_calculus'
ok   Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema
ok   FieldSpecification.WickAlgebra.ι_timeOrderF_superCommuteF_eq_time
ok   Cslib.LambdaCalculus.LocallyNameless.Fsub.Typing.progress
ok   Cslib.SKI.parallelReduction_diamond
ok   Cslib.CCS.bisimilarity_congr_choice
ok   Binius.BinaryBasefold.fiberwise_dist_lt_imp_dist_lt_unique_decoding_radius
ok   Binius.BinaryBasefold.fold_advances_evaluation_poly
ok   interleaved_affine_gaps_imply_tensor_gaps
ok   putnam_1964_a4
ok   putnam_1964_b2
ok   putnam_1995_a3
GO: 15 rows, 15 versions needed, 0 missing, 0.0 GB needed vs 114.6 GB free
```

Before provisioning, the last line lists the missing versions and the disk they need.

### 6. Build the Lean workspaces

```sh
uv run arena provision --primary
uv run arena provision --rest
```

`--primary` clones and builds the Lean version each row is scored on, so runs can start. `--rest` builds the other versions, which `arena submit` needs for its cold checks. Time depends on the number of distinct project and Lean version pairs, not on the number of rows: rows that share a project at the same commit share one workspace. Each pair is a clone, a Mathlib cache download and a `lake build` of the modules the rows need. Measured here, one pair took 5 to 50 minutes (cslib about 5 to 15, arklib and physlib up to 50), and the 12 pairs of the warm-up rows took about 4 hours one after another. `--dry-run` prints the plan first:

```
strata v4.26.0 451e5f047baf -> workspaces/strata-v4.26.0  build Strata.Transform.CallElimCorrect
strata v4.29.1 384e22374e08 -> workspaces/strata-v4.29.1  build Strata.Languages.Core.StatementSemanticsProps
physlib v4.32.0 c48433678e8f -> workspaces/physlib-v4.32.0  build Physlib.Mathematics.VariationalCalculus.Basic
...
putnambench v4.26.0 2df2f0150c27 -> workspaces/putnambench-v4.26.0  build (Mathlib cache only)
```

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
15 runs (15 rows x 1 replicates, profile openrouter, 1 lane(s) at a time); limit $2.5 each; planned spend $37.50
lanes:
  default -> .pi-agent
lane default:
  arena run --profile openrouter --theorem CallElimCorrect.substOldPostSubset --run-id final-CallElimCorrect.substOldPostSubset-gpt-6.1-sol-or-r1 --limit-usd 2.5 --thinking high --cards --code-mode sol --agent-dir .pi-agent
  ...
```

A run takes about one hour. `--jobs 3` runs three rows at a time on one machine. When a run ends, the campaign prints a line such as:

```
12:06:37 done   final-Cslib.SKI.parallelReduction_diamond-gpt-6.1-sol-or-r1 (row Cslib.SKI.parallelReduction_diamond, lane default, exit 0): stop reason spend_threshold, spend $2.5053
```

and a summary table of rows, verified runs and spend at the end. A run's own log ends like this (from the offline run in [Your first run](docs/tutorial/first-run.md), with a $0.10 limit):

```
Core.InitsUpdatesComm: stop spend_threshold
Spent $0.100200 of the $0.10 limit
Submission: none (the original proof stands)
Spend overshot the $0.1 limit by $0.000200 on the last call
```

The limit is checked after each call, so a run can pass it by the cost of its last call (half a cent on the trial runs above). Each run writes its record to `runs/pi-budget/<run-id>/`: `result.json` (stop reason, spend, best proof), `cost.json`, the call ledger, and the candidate graph. A run interrupted by a crash continues with `uv run arena campaign --prefix final --agent-dir .pi-agent --resume RUN_ID ...`.

### 8. Build the submission files

Pass one run per row. The run ids are the ones the campaign printed.

```sh
uv run arena submit --name final --runs RUN_ID_1 RUN_ID_2 ...
```

```
Cslib.SKI.parallelReduction_diamond: cold-checking n480
Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema: cold-checking n462
Cslib.SKI.parallelReduction_diamond: v4.33.0-rc2 pass v4.32.0 pass v4.31.0 pass v4.30.0 pass
Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema: v4.32.0 pass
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
| Cslib.SKI.parallelReduction_diamond | 2.5053 |
| Electromagnetism.ElectromagneticPotential.time_deriv_time_deriv_electricField_of_isExtrema | 2.5025 |
| **Total** | 5.0078 |
| **Mean per problem** | 2.5039 |
| **Maximum per problem** | 2.5053 |
```

The outputs in steps 7 to 9 come from two runs on the warm-up rows.

## Check the harness without spending

```sh
uv run pytest -q -p no:cacheprovider
```

The fast suite runs in under a minute. It needs the workspaces from step 6, and then ends with a line like `1100 passed, 118 skipped`. [Your first run](docs/tutorial/first-run.md) runs the harness end to end against a scripted fake model, with no API calls.

## More

- [`docs/`](docs/) holds the tutorial, how-to guides, reference and explanation pages. [Architecture](docs/explanation/architecture.md) is the place to start reading the code.
- [`addons/README.md`](addons/README.md) lists the optional operator tools (dashboard, Langfuse tracing, account lanes and others). A reproduction needs none of them.
