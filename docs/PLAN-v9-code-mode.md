# Plan: code mode (`--code-mode`), off by default

Owner decision 2026-10-25, after the Codex OOB experiment (memory: codex-oob-experiment). Stock Codex Sol wrote
small programs that called its tools: loops over proof variants, parallel compiles, filtered output. Our harness
gives single tool calls (compile takes up to 4 drafts). This flag gives chosen actors one extra tool, `run`, that
executes a JavaScript snippet calling our own Lean tools. Everything the snippet does still goes through the normal
handlers, so the harness measures and files every attempt exactly as for a direct call. The agent designs every
variant; the harness never sweeps (memory: no-mechanical-closers).

## Flag

`arena run ... --code-mode sol|workers|all`; default `off`.

- run-config.json gets `"code_mode": "sol"|"workers"|"all"` only when not off; a resume reads it back like `open_track`.
- Sol gets env `ARENA_CODE_MODE=1` when the value is `sol` or `all`.
- Workers (arena/pi_rpc.py) get `run` appended to their `--tools` list and env `ARENA_CODE_MODE=1` when the value is
  `workers` or `all`.
- Off: no tool, no text, no behaviour change. Packets are unchanged in every mode (one variable per A/B).

## The `run` tool (packages/arena-pi/extensions)

Registered in arena.ts only when `ARENA_CODE_MODE === "1"`. One parameter: `code` (string).

- `code` is the body of an async JavaScript function, run in `node:vm` in a fresh context that holds only:
  `tools` (compile, goal, search, read, scratch), `print(...args)`, `JSON`, `Math`, `Promise`, plus the standard JS
  built-ins the context provides by itself. No `require`, `process`, `import`, fs, network or timers beyond what vm gives.
  The sync part runs with a vm `timeout` (ms from numbers); the whole snippet has a wall limit.
- `tools.X(args)` calls the same path as the direct tool (`invokeTool(X, args, validKeys)`; compile also
  `kickAutocheck()`). It resolves to `{ ok, text, details }`: text = the reply text the direct tool would return,
  details = the structured reply, ok = not an error. A tool error resolves (never throws), so the snippet can branch.
- Each inner call runs under its own operation id `<outer toolCallId>-c<n>` (n from 1), by running it inside
  `toolContext.run({ ...store, toolCallId: sub }, ...)`. Required: run_control treats a repeated operation id as a
  retry and returns the earlier receipt.
- Limits (agent-text/numbers.yaml):
  - `code_mode_max_calls: 24` inner calls per snippet; the next call throws with the `call_cap` text.
  - `code_mode_parallel: 3` inner calls in flight at once; extra calls wait in order (a simple semaphore).
  - `code_mode_seconds: 900` wall per snippet (600 collides with a literal in packet text, which a lint forbids).
    The snippet runs in a child `node --permission` process with nothing allowed (no fs, child processes, workers or
    network; vm alone is escapable via `tools.x.constructor`), so the five tools are its only reach and code stuck
    after an `await` cannot block pi: on expiry the child is killed,
    queued calls never start, and calls already running complete and file their results.
  - `code_mode_sync_ms: 2000` vm timeout for synchronous code.
  - `code_mode_output_chars: 8000` cap on what the model sees; longer output is cut with the `output_cut` text.
- Reply to the model: the printed lines, then `return` value as JSON when not undefined, then one fact line
  (`calls` text: number of inner calls and their tools). A thrown error or syntax error returns isError with the
  `script_error` text and the message (no host stack).
- Trace: one `appendTrace({ kind: "code_mode_call", parent, id, tool, arguments, ok, text })` per inner call, so
  analysis sees each attempt with its full text.
- If the run stops mid-snippet, inner calls return their run_stopped replies; the snippet ends normally.

## Model-facing text (all strings in agent-text, none in code)

- `agent-text/tools/run.yaml`: `description` and `params.code`. Neutral: describes the API and limits only. No
  advice on what to try, no closer lists, no budget or stop wording (memory: hidden-stop-rule).
- `agent-text/messages/code-mode.yaml`: `call_cap`, `timeout`, `script_error`, `output_cut`, `calls`.
- `agent-text/tool-schemas.json`: add `run` under `tools` (`handler: true`, `code` string, required). Roles are not
  changed; registration is gated by the env flag.

## Tests (one smoke test per feature)

- TS `packages/arena-pi/extensions/codemode.test.ts`: a snippet with a loop and Promise.all over a fake tool
  binding: unique sub ids, parallel cap held, call cap error, output cut, script error, sync timeout.
- Python `tests/test_code_mode.py`: flag off by default; `sol` sets Sol env only; `workers` adds `run` to the worker
  tools and env; run-config field round-trips on resume.
- Golden session (slow, launch gate): one extra case with `--code-mode sol` where the fake model calls `run` with a
  snippet that compiles two drafts in parallel and reads a goal: two nodes filed with distinct operation ids,
  `code_mode_call` trace rows present, output within the cap, trace validation clean.

## A/B (owner starts the runs)

SKI from scratch, Sol + DS-or workers, `--cards`, $1 cap, two runs per arm:
A = current harness, B = `--code-mode sol`. Read per arm: score at $1, score at 15 min, Sol tokens per point,
inner calls per snippet. Workers arm only if B wins.
