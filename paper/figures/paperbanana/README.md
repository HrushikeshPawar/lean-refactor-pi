# PaperBanana figures for the report

Figures for `paper/` drawn with PaperBanana (github.com/dwzhu-pku/PaperBanana) through the Gemini API.

## Layout

- `inputs/`: the method text and drawing rules for each figure (`fig1_pipeline.md`, `fig2_team.md`), checked against the code. `prompt.md` is the one-shot prompt used for the `agy` draft.
- `outputs/round1-defaults/`: first run, PaperBanana defaults (`gemini-3.1-pro-preview` + `gemini-3.1-flash-image-preview`), 2 candidates, 2 critic rounds.
- `outputs/agy/`: drafts from Antigravity's built-in image tool (`agy -p ... --mode accept-edits`).
- `outputs/`: new runs from `pb_compare.py` land here.
- `logs/`: run logs.
- `PaperBanana/` (gitignored, about 900 MB with venv and reference set): the checkout used.

## Rebuild the checkout

```bash
git clone https://github.com/dwzhu-pku/PaperBanana.git PaperBanana
git -C PaperBanana checkout "$(cat PAPERBANANA_COMMIT)"
git -C PaperBanana apply ../paperbanana-nano-banana.patch   # treat gemini-nano-banana-* as image models
cd PaperBanana && cp configs/model_config.template.yaml configs/model_config.yaml
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
```

The reference set downloads on the first run (236 MB).

## Run

`run_pb.sh` reads only `GEMINI_API_KEY` from the repo `.env` and hides `OPENROUTER_API_KEY`, which PaperBanana would otherwise prefer.

```bash
./run_pb.sh plan fig1 inputs/fig1_pipeline.md "<caption>"     # Argon: retriever, planner, stylist -> outputs/fig1.desc.md
# review and edit outputs/fig1.desc.md against the code
./run_pb.sh render fig1 gemini-3-pro-image gemini-nano-banana-2.1   # same description, both image models, 2 critic rounds each
```

The text model is `gemini-4-argon` (`MAIN` in `pb_compare.py`).

## Hand-planned renders (Nov 5): `render.py` / `run_render.sh`

Planner, stylist and critic are done by hand (Claude); Gemini only draws. Descriptions are versioned in `descriptions/`, renders in `outputs/<desc>__<model>.png` (2752x1536).

```bash
./run_render.sh descriptions/fig1_pipeline.v4.md gemini-nano-banana-2.1 [gemini-3-pro-image]
```

| Round | gemini-3-pro-image (Nano Banana Pro) | gemini-nano-banana-2.1 |
|---|---|---|
| fig1 v1 | 3 workers, graph->Lean arrow, result.json fed from ledger | 4 workers; typo "at at", extra packet arrow |
| fig1 v2 | still 3 workers, ledger->result.json | ledger->proofs.jsonl, tools line->result.json |
| fig1 v3 | not run | ledger->result.json labelled "tools" |
| fig1 v4 | not run | all facts right; cosmetic: extra packet arrow, doubled dashed frame, "{- tools" |
| fig2 v1 | garbled "read", Lean->graph arrow | clean text, merged bottom arrows |
| fig2 v2 | graph<->Lean arrow (banned) | passes every constraint |

Finalists: `outputs/fig1_pipeline.v4__nano-banana-2.1.png`, `outputs/fig2_team.v2__nano-banana-2.1.png`.
Nano Banana 2.1 follows layout constraints; Nano Banana Pro ignored the same hard constraints twice.
