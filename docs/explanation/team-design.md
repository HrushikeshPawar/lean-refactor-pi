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

`delegate` returns a job id at once. A job is a task for one worker. The harness opens a line of work for it and measures what the worker's attempts then save, and a message to a running job is steered into that job's current turn.

Four worker sessions run at once (`WORKER_SLOTS` in `arena/models.py`). A merge job may take one extra slot, and only one merge job does at a time. A queued job waits for a real process exit, and a cancelled job keeps its slot until its child is gone. The reason is spend. A slot freed before the process dies would let a new worker start while the old one still bills.

Jobs have scopes with different lifetimes.

- A trim job runs for the whole run on the newest best and takes the small token-level edits.
- A token island pushes toward proofs with fewer branches. A heartbeat island is judged only on heartbeats. A family island holds a structure distinct from the others.
- A proof job tries one whole-proof alternative from a saved node. A step job reworks one step range or hole.
- A merge job combines closed nodes into one proof. The harness starts it itself when two or more jobs have new closed nodes and the slot is free.

The harness ends an island when it stops improving, after a number of consecutive turns without a new island best (`island_stale_turns`).

## What the harness shares

Workers do not relay results. The harness keeps one board of lines of work, each with an id such as I3, and every attempt's measured result; the model only names a line (an `idea` on a compile or scratch) and the harness counts. New bests, wins and dead ends reach trim and merge jobs, and token, heartbeat and family islands hear only the structure labels already tried. Sol reads a portfolio of structures and a list of gaps, such as no open structure besides the best's or two closed structures nothing combines. If Sol leaves a gap unanswered for `gap_sol_turns` of its own requests, the harness starts the job itself in a free normal slot (a family island, or the merge job) and tells Sol, who can message or cancel it. `ideas` with no argument returns a board of the best proof's steps ordered by cost.

Run state arrives as context, not as text pasted into tool replies. The extension flushes one hidden `arena-context` message per turn with updates, notices and the spend line. Tool replies then stay short.

## Receipts and recovery

Each delegation is a receipt written to `control.jsonl` before the child process opens, and a repeated operation id with the same arguments returns the same receipt. If the runner dies, `orchestration.reconcile` reads the ownership rows and decides, for each job, whether its child process is still running. A resumed run can then continue the same jobs and the same spend total. The cost is bookkeeping in `arena/run_control.py` and `arena/orchestration.py`.
