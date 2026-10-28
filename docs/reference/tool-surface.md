# Tool surface

The Pi extension in `packages/arena-pi/extensions/` registers the tools that a model can call. Each tool's schema is in `agent-text/tool-schemas.json`, and its description and parameter text are in `agent-text/tools/<tool>.yaml`. The extension builds the typed schema in `tool_schema.ts`. A tool with `handler: true` runs through the campaign handler in Python (`arena protocol`).

## Roles

`roles` in `tool-schemas.json` lists the tools per actor. A session is a worker when `ARENA_WORKER_THEOREM` is set, otherwise the orchestrator (`sol`).

| Role | Tools |
| --- | --- |
| `worker` | `compile`, `goal`, `search`, `read`, `scratch`, `card`, `ideas` |
| `sol` | `compile`, `goal`, `search`, `read`, `scratch`, `card`, `ideas`, `delegate`, `jobs`, `await_results`, `cancel` |

Two tools are not in `roles`. `patterns` is registered only when `ARENA_CARDS=1` (`arena run --cards`). `run` is registered only when `ARENA_CODE_MODE=1` (`arena run --code-mode sol` or `all`).

## Parameter schema conventions

| Key | Meaning |
| --- | --- |
| `required` | The parameter is mandatory. Other parameters are optional. |
| `exclusive` | At most one of the listed parameters may be present. |
| `requireOne` | Exactly one of the `exclusive` parameters must be present. |
| `maxItemsFrom`, `maxLengthFrom` | The limit is a `numbers.yaml` key, resolved when the schema is built. |
| `description` | A key under `params` in the tool's YAML file. |

## compile

Compile up to `compile_max_drafts` proof drafts, or apply one graph edit. Exactly one of `drafts`, `splice`, `fill`, or `merge` is required.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `drafts` | array of string | Whole theorems, `by` plus tactics, or tactic lines. 1 to `compile_max_drafts` items. |
| `splice` | object | `steps` (required, inclusive range such as `s2-s3`), `text` (required), `base` (default: the focus). |
| `fill` | object | `hole` (required, such as `n2.h1`), `text` (required). |
| `merge` | object | `take` (required, array of `{from, step}`), `base` (default: the focus). |
| `base`, `node` | string | Node under which drafts are filed. `node` is an alias. |
| `from` | string | Parent node recorded with the result. |
| `move` | string | What the change does, in general words. At most `idea_field_chars` characters. |
| `when` | string | The condition that makes the change apply. At most `idea_field_chars` characters. |
| `check` | `tokens` or `lean` | `tokens` counts tokens without Lean. Default: `lean`. |

The reply gives each node its id, outcome, errors, open holes with goals, and price.

## goal

Return the goals at a node line or hole. Each snippet in `try` replaces that line's whole step or that hole and reports its verdict, tokens, and remaining goals.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `node` | string | Node id. |
| `hole` | string | Open hole id. |
| `line` | number | One-based line of the node's proof. Needs `node`. |
| `try` | array of string | At most `goal_try_max` snippets. |

## search

Search declarations visible from the theorem's imports. Returns handles, signatures, and locations.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `queries` | array of string | At least one query. |
| `kind` | `name`, `type`, or `text` | Search mode. |
| `after` | string | Name prefix. Works with `kind` `name`. |

## read

Return pinned source, a node's prices, diff, outline, tree, or graph map, or a stored scratch experiment.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `view` | `source`, `prices`, `diff`, `outline`, `tree`, `map`, or `tree:N` | What to return. `N` is a positive integer depth. |
| `node` | string | Node id. Required for every view except `map`. |
| `hole` | string | Open hole id in full form. Send without `node`. |
| `step` | string | Step id. Send with view `outline`. |
| `against` | string | Comparison node. Send with view `diff`. |
| `experiment` | string | Scratch experiment id. Returns the submitted code and outcome without running Lean. |
| `ref` | string | Stored evidence reference. |
| `handle` | string | Declaration handle from `search`, or file lines. |

## scratch

Run an isolated Lean experiment, or submit an exact target replacement. Exactly one of `code` or `replacement` is required. Each is at most `scratch_max_chars` characters. Every accepted input gets an experiment id that `read` can return. A local experiment OK is not target certification.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `code` | string | Lean commands, examples, or a complete target theorem. |
| `replacement` | string | Proof text that replaces a range or hole. |
| `at` | object | Where `replacement` applies: `node` (required) plus exactly one of `steps` (two integers) or `hole`. |
| `helpers` | array of string | Experiment ids whose recorded snippets this call depends on. |
| `note` | string | Short label. |

## card

Update the actor's own card, the one current note that other actors read. Send only the field that changed. An empty string clears a field.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `focus` | string | What the actor works on now and why. |
| `asks` | string | What the actor needs from the orchestrator or the others. |

## ideas

Look up what the team already tried on a step. With no parameters it returns the board: the run best's costliest steps and, per step, the attempts, best gain, open hypotheses, and dead ends. The reply lists at most `idea_query_rows` changes with at most `idea_query_ids` attempt ids each.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `node` | string | Node id. Send with `step`. Default: the actor's focus. |
| `step` | string | Step id such as `s2`. |
| `tactic` | string | A tactic word to look up. |

## patterns

Return reference cards for a proof step. Registered only with `--cards`. Cards come from `agent-text/cards.json`, ranked by the code in the step that a card changes, then by the step's tactics and the constants in its goal. A card shown before is not returned again.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `node`, `step` | string | A saved step. |
| `text` | string | Any snippet, instead of a saved step. |
| `position` | `opening`, `middle`, or `closing` | Position of the step in the proof. |

## delegate

Orchestrator only. Give one hypothesis to a worker. The harness numbers each delegation and each message to a running job as H1, H2, and so on.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `task` | string | Required. What the worker does. |
| `expect` | string | The expected change with a figure and unit, such as `s2-1000-HB-saved`. The digest reports confirmed, partly, refuted, or open. |
| `scope` | `proof`, `step`, `island`, `trim`, or `merge` | Required for a fresh job. Rejected on a follow-up. |
| `objective` | `tokens` or `heartbeats` | For scope `island` only. Omit for a family island judged on score. |
| `job_id` | string | An existing job to message or resume. Omit to start a fresh job. |
| `at` | object | Anchor of a fresh job: `node`, plus exactly one of `steps` (two integers) or `hole` for scope `step`. For scope `merge`, `nodes` lists two or more node ids and the first is the base. |

A follow-up sends `task` and `job_id` and keeps the job's anchor. A running job receives it after its current step. A settled job resumes its session.

## jobs

Orchestrator only. Read the actor's jobs in the states queued, active, settled, and cancelling. Starts no model work.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `job_ids` | array of string | Jobs to include. Default: every delegated job. |

## await_results

Orchestrator only. Wait for workers without spending. Returns after at most `await_timeout_minutes` minutes with the nodes the workers saved, their scores and checks, and the settled jobs with each worker's last report.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `cursor` | string | Omit. The harness tracks what the actor has received. |
| `job_ids` | array of string | Jobs to wait for. Default: every delegated job. |

## cancel

Orchestrator only. Cancel one job. The model slot stays occupied until that worker has exited.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `job_id` | string | Required. |

## run

Registered only with code mode. `code` is the body of an async JavaScript function. The program can call `tools.compile`, `tools.goal`, `tools.search`, `tools.read`, and `tools.scratch` with the same arguments as the direct tools. Each call resolves to an object with `ok`, `text`, and `details`. A tool error resolves with `ok: false`. Each call is filed and measured like a direct call and is journaled as `code_mode_call`.

| Parameter | Type | Meaning |
| --- | --- | --- |
| `code` | string | Required. |

| Limit | `numbers.yaml` key | Default |
| --- | --- | --- |
| Inner calls per run | `code_mode_max_calls` | 24 |
| Calls in flight at once | `code_mode_parallel` | 3 |
| Seconds per snippet | `code_mode_seconds` | 900 |
| Output characters shown | `code_mode_output_chars` | 8000 |

The snippet sees `print(...)` output and the returned value. Files, network, and processes are unavailable. `require` gives Node built-ins `util`, `assert`, and `crypto`.

## Shared behavior

- A mutating operation uses `ARENA_TOOL_CALL_ID` as its `operation_id`. A repeated id with the same arguments returns the earlier receipt. See [run directory](run-directory.md).
- Every call is stamped in `trace-journal.jsonl` as `tool_call` and `tool_result`.
- A footer from `agent-text/messages/footer.md` follows each tool result and reports the run limit and settled spend.
- When settled spend reaches the limit, the extension sends no further provider request. A message that already holds tool calls finishes that batch, then the run stops.
