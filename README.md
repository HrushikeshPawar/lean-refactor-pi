# Lean Refactor Arena harness

This harness lets LLM agents shorten Lean 4 proofs for the Lean Refactor Arena competition. For each benchmark row, an orchestrator model and a cheaper worker model run inside the Pi coding agent, with a Lean checker and a budget meter. The harness measures. The agents refactor. `arena submit` then collects the best verified proof per row into the files the competition accepts.

## Requirements outside the repo

- A Linux machine with about 30 GB of RAM for three runs at once, and at least 150 GB of free disk. The 20 provisioned Lean workspaces take about 66 GB.
- `elan`, the Lean toolchain manager. Provisioning installs each toolchain that a benchmark row needs.
- `git`, to clone the Lean workspaces.
- Node.js, for the Pi coding agent. The repo pins Pi 1.4.0 in `pyproject.toml` (`[tool.arena.pins]`).
- `uv`, to manage Python and the workspace packages.
- Credentials for the profile you use (see [The two profiles](#the-two-profiles)).

## Set up

```sh
uv sync
uv run arena fetch-official
uv run arena doctor
uv run arena provision
uv run arena bench check
```

`fetch-official` downloads the pinned organizer files into `vendor/` and checks their hashes. `doctor` checks pins, vendor files, the benchmark hash, and prices. `provision` clones and builds the Lean workspaces for every benchmark row. It takes hours: about 5 hours for 12 Lean versions was measured, and a full 60-row benchmark may need about 25 hours. Use `uv run arena provision --primary` first to build only the version each row is measured on. `bench check` confirms the benchmark file is complete and that disk is enough.

Copy `.env.example` to `.env` and fill in the keys you need.

## Run a campaign

```sh
uv run arena campaign --prefix final --profile subscription --agent-dir ~/.pi/agent --rows ROW1,ROW2 --replicates 1
```

Add `--dry-run` to print the planned runs and spend without starting any. A campaign runs one `arena run` per row and replicate. To spread rows over several accounts, pass `--lanes FILE` instead of `--agent-dir`. See [Run a campaign](docs/how-to/run-a-campaign.md).

## Build the submission

```sh
uv run arena submit --name final --runs RUN_ID_1 RUN_ID_2 --archive --commit REF
```

`arena submit` writes `proofs.jsonl`, `provenance.json`, and a code archive under `runs/submission/final/`. It cold-checks every Lean version of each row. It uploads nothing. See [Build the submission](docs/how-to/build-the-submission.md).

## The two profiles

`models.yaml` defines the profiles. Each names one orchestrator and one worker.

| Profile | Orchestrator | Worker | Credentials |
| --- | --- | --- | --- |
| `subscription` | Sol through Codex OAuth | DeepSeek through OpenCode Go | Pi login in the agent dir |
| `openrouter` | Sol through OpenRouter | DeepSeek through OpenRouter | `OPENROUTER_API_KEY` |

The `openrouter` profile is the reproduction profile: anyone with an OpenRouter key can repeat a run. The `subscription` profile bills against subscriptions, so cost is counted at list price.

## The budget rule

Each run has one spend limit, `spend_limit_usd: 2.5` in `models.yaml`. The harness sums the actual cost of every model call, for the orchestrator and the worker together. When the sum reaches the limit, the run stops. There are no per-model or per-actor caps. `--limit-usd` can only lower the limit.

## Expected time

A run takes about one hour on average. A 60-row campaign with three lanes needs about 28 hours of run time, plus provisioning. During a run Lean compiles only the measurement version of a row. `arena submit` checks the other versions.

## More

- [`addons/README.md`](addons/README.md) lists the optional operator tools: dashboard, Langfuse, accounts, and others.
- [`docs/`](docs/) holds the tutorial, how-to guides, reference, and explanation pages.
