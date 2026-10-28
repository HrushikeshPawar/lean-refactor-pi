# Open track on Modal (Qwen 3.8, Gemma 4, Leanstral 1.5): experiment record

## Question

Can an open-weight model, served on at most four A100-80GB GPUs on Modal, run the harness as the main agent? The open track rules require public weights and a 48 h limit.

## Setup

- Replay: 20 turns of the v9-plan-ski-01 run were replayed through vLLM 0.32.0 on Modal (`qwen_batch.py`). Each draft was compile-checked with the harness fast check (`compile_check.py`).
- Live: SKI runs of 10 to 30 minutes through a deployed endpoint (`serve.py`, `llm_proxy.py`).
- Scripts: `qwen_batch.py`, `serve.py`, `llm_proxy.py`, `extract_turns.py`, `compile_check.py`, `judge.py`, `timed_run.py`. The runbook (`runbook.md`) is the pre-run plan. Its line 3 ("Nothing was deployed") is out of date; Modal was deployed and used.

## Result

Replay (`compare.md`, totals per source):

| source | drafts | compiling | rate |
|---|---|---|---|
| deepseek | 18 | 9 | 50% |
| Qwen 3.8 (qwen38) | 12 | 5 | 42% |
| Qwen 3.8, MTP, kv8 | 13 | 4 | 31% |
| Gemma 4 31B (MTP) | 13 | 3 | 23% |
| Leanstral 1.5, TP2 | 21 | 5 | 24% |

Live, from the summary in the inventory record: modal-ls-ski-01 best 35.12, -02-think 33.0, -03-nothink 36.63, -04-autowork 47.49, -05-30min 49.47 (403 tok, 727 hb), against DeepSeek at about 69 on SKI. The orchestrator never delegated unaided (four idle notices).

Spend: about $9.3 to $10 of Modal credits; $0 billed.

## Verdict

Not competitive. The closed track at $2.5 remains the submission track. Owner decision of 2026-10-27: closed track only. The open track (Modal, Qwen, Leanstral) leaves the submission path and stays here as a finished record.

## Running the scripts now

Paths moved from `tools/modal/` to `experiments/open-track-modal/`. Run from the repo root:

- `modal run experiments/open-track-modal/qwen_batch.py --preset qwen38 --download-only` (and the other presets listed in its header)
- `modal deploy experiments/open-track-modal/serve.py` (set `<modal-workspace>` to your Modal workspace first)
- `uv run python experiments/open-track-modal/extract_turns.py RUN --list`
- `uv run python experiments/open-track-modal/compile_check.py`
- `uv run python experiments/open-track-modal/judge.py runs/qwen-replay/<stamp>`
- `uv run python experiments/open-track-modal/timed_run.py --work-seconds 600 -- <arena run args>`

Needs the harness at tag v9. `extract_turns.py` imports `arena.replay`, `compile_check.py` imports `arena.campaign` and calls `arena eval`, and `timed_run.py` drives `arena run`. `serve.py`, `qwen_batch.py`, `llm_proxy.py` and `judge.py` import nothing from `arena/`. The `runs/` inputs (replay payloads, run dirs) are not tracked and must be regenerated or copied in.
