# About the team design

A run is a team of two model roles. Sol is the orchestrator, and DeepSeek V4.1 Flash instances are the workers. This page explains why the roles split that way, what each role can do, and how the harness keeps them in step.

## Why two roles

The profiles in `models.yaml` name exactly two roles. The `subscription` profile pairs `gpt-6.1-sol` with `deepseek-v4.1-flash`. The `openrouter` profile pairs the same two models through OpenRouter pinned endpoints, which is the reproduction config.

The split follows price and judgment. DeepSeek costs 0.15 and 0.60 dollars per million input and output tokens, against 2.0 and 10.0 for Sol. Workers make many cheap attempts. Sol decides which structure to try, reads results, and merges findings into the best proof. On the SKI row, the v9 team of Sol over DeepSeek workers scored 80.86 and 79.62, against 76.1 to 77.4 for the earlier Sol and DeepSeek finals ([results history](results-history.md)). The price split has a limit. Sol still accounted for about 58 to 60 percent of spend in the team runs measured, mostly by re-reading a long context each turn.

The harness keeps the roles from drifting. Sol is told it is the designer who keeps compiling between worker results, not a relay. Workers are told they cannot delegate and that the graph they write into is shared.

## Tools

Both roles share five proof tools.

- `compile` checks up to four drafts, or applies one graph edit (splice, fill or merge), and returns each node's outcome, errors, open holes and price.
- `goal` returns the goals at a line or a hole, and can try snippets there.
- `search` finds declarations visible from the theorem's imports.
- `read` returns pinned source, a node's prices and diff, an outline, or the graph map.
- `scratch` runs an isolated Lean experiment.

Both roles also have `card` and `ideas`. A card is one short note per actor with a focus and the asks. `ideas` looks up what the team tried on a step and what it measured.

Sol alone has `delegate`, `await_results`, `jobs` and `cancel`. A worker has none of them. `--cards` adds `patterns` to every actor, and `--code-mode sol|workers|all` adds `run`, a JavaScript snippet that can call only the proof tools. Both flags are off by default. The Pi launch line is the allowlist, not the prompt, so a worker cannot call a tool it was not started with (`arena/pi_rpc.py`).

Tool descriptions and every other model-facing string live in `agent-text/`, not in code. `agent-text/numbers.yaml` holds the counts and limits, and `arena text budget` regenerates the word-count table in `agent-text/README.md`.

## Jobs and slots

`delegate` returns a job id at once. A job is a hypothesis for one worker, written as a task plus `expect`, the change Sol expects, such as a number of heartbeats saved. The harness numbers each delegation H1, H2 and so on, and measures what the worker's attempts then save. Sol reads the verdict against its own `expect`, and a message to a running job is steered into that job's current turn.

Four worker sessions run at once (`WORKER_SLOTS` in `arena/models.py`). A merge job may take one extra slot, and only one merge job does at a time. A queued job waits for a real process exit, and a cancelled job keeps its slot until its child is gone. The reason is spend. A slot freed before the process dies would let a new worker start while the old one still bills.

Jobs have scopes with different lifetimes.

- A trim job runs for the whole run on the newest best and takes the small token-level edits.
- A token island pushes toward proofs with fewer branches. A heartbeat island is judged only on heartbeats. A family island holds a structure distinct from the others.
- A proof job tries one whole-proof alternative from a saved node. A step job reworks one step range or hole.
- A merge job combines closed nodes into one proof. The harness starts it itself when two or more jobs have new closed nodes and the slot is free.

The harness ends an island when it stops improving, after a number of consecutive turns without a new island best (`island_stale_turns`).

## What the harness shares

Workers do not relay results. The harness writes an idea log of every attempt with its measured effect. New bests, wins and dead ends reach trim and merge jobs. Token, heartbeat and family islands hear only the structure labels already tried, so trunk edits do not pull them back to the trunk. Sol reads a digest with one line per hypothesis whose measurements changed. It also has a line for a hypothesis with no compiled attempt, a line for each structure that is new or has a better score, and a line when the best has no structure challenger. `ideas` with no argument returns a board of the best proof's steps ordered by cost.

Run state arrives as context, not as text pasted into tool replies. The extension flushes one hidden `arena-context` message per turn with updates, notices and the spend line. Tool replies then stay short.

## Receipts and recovery

Each delegation is a receipt written to `control.jsonl` before the child process opens, and a repeated operation id with the same arguments returns the same receipt. If the runner dies, `orchestration.reconcile` reads the ownership rows and decides, for each job, whether its child process is still running. A resumed run can then continue the same jobs and the same spend total. The cost is bookkeeping in `arena/run_control.py` and `arena/orchestration.py`.
