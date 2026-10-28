# About the architecture

The harness has a small core and a ring of addons. This page explains why the line sits where it does and follows one run from the command to `result.json`.

## Core and addons

The core is `arena/`, `packages/arena-pi/` and `agent-text/`. It runs one theorem, runs a campaign of theorems, builds a submission, and provisions the Lean workspaces. Nothing else is needed to get a proof and a score.

The addons live in `addons/*`. Each one is a member of the uv workspace listed in the root `pyproject.toml`, and each has its own entry point and README. They cover the live dashboard, Langfuse tracing, readers for old run directories, the Lean speed bench, operator checks, cross-run hybrids, and account quota.

Dependencies run one way. An addon may import the core. The core never imports or names an addon. `tests/test_core_boundary.py` enforces this by scanning every `.py` and `.ts` file under `arena/` and `packages/arena-pi/extensions/` and failing on any import line that names an addon, a dashboard, a viewer, a replay tool or a hybrid. A second test plants a probe import to prove the scan catches one.

Two choices follow from the rule.

- Tooling that reads a run directory only needs the run schema and the ledger files, so a viewer can change daily without touching a run. The cost is that a few addons reach into private core helpers, such as `arena.campaign._proof_reader`. Those names are the real contract, and a rename in the core breaks the addon's tests, not a run.
- Optional behavior reaches the core through a narrow hook instead of an import. `arena run --pi-extension DIR` loads an extra Pi extension after `arena.ts`, and that is how Langfuse tracing attaches. `build_submission(..., refine=...)` lets `arena-hybrids` change the selection before the ledger is written. A run without the hook behaves the same, minus the trace.

Old-run readers sit in `addons/legacy-runs`. The core opens a run directory only if its `run-config.json` carries the current `run_schema`, and `open_run` raises `RunSchemaError` otherwise. A reader of older shapes in the core would be a second path for every ledger read, and [the design rules](design-rules.md) forbid that.

## The run path

`arena run` is the one command that spends money. Its steps, in order:

1. **Validate at the boundary.** `arena/cli/run.py` checks the profile, the thinking level, the run id, the theorem name, and that `--limit-usd` is above 0 and at most `spend_limit_usd` in `models.yaml`. A resume must match the original theorem, profile and limit.
2. **Lease Lean.** The runner starts or finds the shared Lean service and leases the workspace of the row's measurement version. [The Lean runtime page](lean-runtime.md) explains why that is one version only.
3. **Initialize the baseline.** `campaign.init` writes `run-config.json` with its `run_schema` stamp, writes `packet.txt`, copies the tracked project files into `scratch/project`, and files the pinned reference proof as the first candidate, node and focus. Every run starts from that proof and nothing else.
4. **Gate Lean.** `lean_health.gate` warms the workers and compiles the reference proof on the measurement version. A row whose reference check fails or times out is stopped as `lean_unhealthy` with no model spend, and the process exits with code 75 so a campaign moves to the next row.
5. **Start Pi.** The runner starts the `pi` process with `--no-builtin-tools` and `--no-extensions`, then loads `packages/arena-pi/extensions/arena.ts` explicitly. The environment carries the numbers from `models.yaml`, including `ARENA_LIMIT_USD`. A `Coordinator` socket in the runner owns the live worker processes.
6. **Run the team.** The orchestrator is the Pi process. The extension registers the tools, settles the cost of each call, and writes `cost-ledger.jsonl`. Delegated jobs open child Pi processes as workers through `arena/orchestration.py`, and every worker shares the run directory and the spend total. [The team design page](team-design.md) covers the roles.
7. **Stop.** The run ends when the model stops, when settled spend reaches the limit, when the operator interrupts, when the Lean breaker trips, or when a provider usage limit hits. Each path writes a durable stop row.
8. **Drain and choose.** `finish` gives queued full checks up to 180 seconds to complete with no model cost, picks the best verified candidate with `submission`, and writes `result.json`. `result.json` holds the stop reason, spend, limit, and the best candidate with its tokens, heartbeats and score.

The runner never trusts the happy path to leave artifacts. `finish` writes `cost.json` and `result.json` even for a killed or crashed run, because the campaign tables and the submit step read them.

## Campaign lanes

`arena campaign` plans a set of runs, then launches each as a child `arena run` process. Run ids join the prefix, the row, the orchestrator model and the replicate number, so a plan is reproducible and `--dry-run` prints every command without starting one.

A lane is one Pi agent directory, that is, one account's login. `--agent-dir PATH` gives one lane. `--lanes FILE` gives a YAML list of `{name, agent_dir}`. Rows are dealt to lanes in turn, all replicates of a row stay on one lane, and each lane runs one run at a time. `--jobs` does not combine with `--lanes`, because a lane's quota is the thing the lane count protects.

`--resume RUN...` restarts runs from their own `run-config.json`, which is how a run stopped by a usage limit continues on another lane. A campaign holds a lock so only one campaign runs at a time, and it reaps lingering processes after each run.

## Submit

`arena submit --name NAME --runs RUN...` prepares files under `runs/submission/NAME/`. It never contacts a network service. The steps are select, static gate, cold gate, ledger, emit, and optionally an archive of a named clean commit.

Each row comes from one named run. Two runs for the same row are refused, because a row that mixes runs breaks the one-run budget account in `provenance.json`. The cold gate compiles each chosen proof on every listed toolchain, one at a time, because a run only compiled the measurement version. `arena submit budget-table` renders the per-row spend table from the provenance file.

Cross-run recombination is an addon. `arena-hybrids submit` wraps the same build and passes a `refine` hook.
