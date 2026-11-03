# Configuration reference

The harness reads configuration from three places: `models.yaml`, the `[tool.arena]` table in `pyproject.toml`, and environment variables. Numbers that appear in model-facing text live in `agent-text/numbers.yaml` instead. See [agent-text layout](agent-text-layout.md).

## models.yaml

`arena/models.py` parses and validates `models.yaml` at the repository root. It reads only a subset of YAML: nested maps, flow lists `[a, b]`, flow maps `{k: v}`, scalars, and comments. A missing or invalid key raises `ModelConfigError` before any run starts.

### Top-level keys

| Key | Type | Meaning |
| --- | --- | --- |
| `provider` | string | Default Pi provider for a model that sets no `provider`. Required. |
| `provider_timeout_ms` | positive integer | A request with no response is cut after this many milliseconds. Required. |
| `spend_limit_usd` | positive number | Ceiling for a run's spend. `--limit-usd` may ask for less. The extension reads the run limit as `ARENA_LIMIT_USD`. Required. |
| `outage_limit_ms` | positive integer | How long the extension keeps retrying through a provider outage. Required. |
| `stream_idle_s` | positive number | A request whose assistant message has not grown for this many seconds is aborted. Required. |
| `retry` | map | `max_retries`, `base_delay_ms`, `max_delay_ms`, each a positive integer. Required. |
| `thinking` | map | `default` (a reasoning level) and `levels` (the list of valid levels). `default` must appear in `levels`. Required. |
| `builtin_providers` | list | Providers that Pi ships with its own login. A model may name one without registration. |
| `providers` | map | Providers that Pi does not ship. See below. |
| `profiles` | map | Run profiles. See below. Required. |
| `models` | map | One entry per model. See below. Required. |

### providers

Each key names a provider that the Arena extension registers with Pi at start. Each entry needs three string keys.

| Key | Meaning |
| --- | --- |
| `base_url` | Endpoint root. |
| `api` | Wire protocol name that Pi understands, for example `openai-completions`. |
| `api_key_env` | Name of the environment variable that holds the key. `arena run` loads `.env` first. |

### profiles

`arena run --profile NAME` picks the orchestrator and worker from a profile. Each profile has exactly two keys, `orchestrator` and `worker`, and each value names an entry of `models`.

### models

Each entry under `models` is keyed by the name that profiles use.

| Key | Type | Meaning |
| --- | --- | --- |
| `price` | map | Exactly `input`, `output`, `cache_read`, `cache_write`, each a non-negative number in USD per million tokens. |
| `context_window` | positive integer | Model context size in tokens. |
| `max_tokens` | positive integer | Largest completion the endpoint allows. |
| `request_output_tokens` | positive integer | Output ceiling for one request. Must not exceed `max_tokens`. Passed to the extension as `ARENA_REQUEST_OUTPUT_TOKENS`. |
| `compaction` | map | `at_tokens` (context size that triggers compaction, below `context_window`) and `keep_recent_tokens`. Required. |
| `provider` | string | Provider for this model. Must be the default provider, a key of `providers`, or an entry of `builtin_providers`. |
| `id` | string | Provider-side model id. Defaults to the entry name. |
| `name` | string | Display name for a registered provider. |
| `reasoning` | boolean | Required when `provider` is a key of `providers`. |
| `peak` | map | Optional peak pricing: `multiplier` (a number above 1), `weekdays` (a list of `mon` to `sun`), `utc` (a list of `HH:MM-HH:MM` windows, start before end). A call made inside a window has its cost scaled by `multiplier`. |
| `compat` | map | Passed through to Pi for a registered provider, for example `open_router_routing`. |

The shipped profiles are `subscription` and `openrouter`.

## [tool.arena] in pyproject.toml

| Key | Reader | Meaning |
| --- | --- | --- |
| `benchmark` | `arena/engine.py` | Path of the benchmark JSONL file, relative to the repository root. Required. |
| `pins.pi_version` | `arena doctor` | Pi version the harness expects. |
| `pins.<name>.repo` | `arena fetch-official` | Source repository of a pinned organizer repository. |
| `pins.<name>.revision` | `arena fetch-official` | Pinned revision. |
| `pins.<name>.files` | `arena fetch-official` | Map of file path to expected sha256. A mismatch fails the fetch. |

The shipped pins are `arena-space` and `lean-refactor`. `arena fetch-official` writes their files under `vendor/`.

## Environment variables

`arena run` loads unset `KEY=value` lines from `.env` at the repository root into the process environment. It never prints values.

### Set by the operator

| Variable | Reader | Meaning |
| --- | --- | --- |
| `ARENA_RUNS_ROOT` | `arena/engine.py` | Directory for runs, caches, and evaluations. Default: `runs/` at the repository root. Tests point it at a temporary directory. |
| `ARENA_TEXT_DIR` | Python and the extension | Directory of model-facing text. Default: `agent-text/`. |
| `ARENA_LEAN_TIMEOUT` | `arena/engine.py` | Seconds that one model-lane Lean check may take. Default: 180. `arena run` sets it per row after a health measurement. |
| `ARENA_LEAN_GATE` | `arena/lean_health.py` | The value `0` turns off the Lean health gate. For offline tests with a fake Lean. |
| `ARENA_LEAN_SERVICE_DIR` | `arena/lean_session.py` | Directory of the Lean session service. Falls back to `XDG_RUNTIME_DIR`. |
| `ARENA_LEAN_TOKEN_DIR` | `arena/lean_session.py` | Directory of session tokens. Falls back to a folder under `XDG_RUNTIME_DIR`, then `/tmp`. |
| `ARENA_SUBMIT_MIN_FREE_GB` | `arena/submit/gates.py` | Free disk space that `arena submit` requires. Default: 8. |
| `XDG_RUNTIME_DIR` | `arena/lean_session.py` | Fallback location for session sockets and tokens. |
| `LEAN`, `LEAN_SYSROOT`, `LEAN_PATH` | `arena/engine.py` | Read from `lake env` output to find the Lean binary and library path. The harness reorders `LEAN_PATH`. |
| Provider key variables | `models.yaml` | Each name in a provider's `api_key_env`, for example `OPENROUTER_API_KEY`. |

### Set by the harness for Pi and its tool processes

`arena run` and the worker launcher set these for the Pi process. The Arena extension and every tool process inherit them. Do not set them by hand.

| Variable | Meaning |
| --- | --- |
| `ARENA_RUN_ID`, `ARENA_RUN_DIR` | Run identity and directory. |
| `ARENA_ACTOR_ID` | Actor name. Required: `Identity.from_env` raises when it is unset. |
| `ARENA_SESSION_ID`, `ARENA_JOB_ID`, `ARENA_ACTIVATION_ID`, `ARENA_GENERATION` | Rest of the actor identity. An empty generation is left unset. |
| `ARENA_WORKER_THEOREM` | Theorem name for a worker session. |
| `ARENA_MODEL`, `ARENA_PI_MODEL_ID` | `models.yaml` entry name and the id Pi selects. |
| `ARENA_MODELS_JSON` | Models and registered providers in the shape the extension reads, from `arena.models.pi_json`. |
| `ARENA_LIMIT_USD` | The run's spend limit. Must be a positive number. |
| `ARENA_REQUEST_OUTPUT_TOKENS`, `ARENA_STREAM_IDLE_S`, `ARENA_OUTAGE_LIMIT_MS`, `ARENA_RETRY_BASE_MS` | Values copied from `models.yaml`. |
| `ARENA_BUDGET_REQUIRED` | `1` makes the extension enforce the spend limit. |
| `ARENA_BUDGET_REPORT_PATH` | File that receives the spend report, `cost.json` in the run directory. |
| `ARENA_AUTOCONTINUE` | `1` makes the extension continue after a finished turn. `0` with `--preflight`. |
| `ARENA_CARDS` | `1` registers the `patterns` tool and cards. Set by `--cards`. |
| `ARENA_CODE_MODE` | `1` registers the `run` tool. `arena run` sets it when `--code-mode` is `sol` or `all`. |
| `ARENA_ALL_TOOLCHAINS` | `1` makes the run lease, warm and check every provisioned toolchain. Set by `--all-toolchains`; `arena run` clears it otherwise. |
| `ARENA_ISLAND` | `1` marks an island worker session. |
| `ARENA_ANCHOR` | JSON anchor of a worker job. |
| `ARENA_LEAN_SESSION`, `ARENA_LEAN_RUN_ID` | Socket and run id of the Lean session service. |

### Set by the extension around one tool call

| Variable | Meaning |
| --- | --- |
| `ARENA_TOOL_CALL_ID` | Id of the Pi tool call. |
| `ARENA_REQUEST_ID` | Id of the provider request that produced the call. |
| `ARENA_TURN` | Turn number. |

`arena/traces.py` `call_context` reads these three and stamps them on ledger rows.
