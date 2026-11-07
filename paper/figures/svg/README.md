# Hand-built SVG figures (current choice)

Figures for the report, generated as vector SVG/PDF/PNG by small Python scripts. Facts follow the verified
descriptions in `../paperbanana/descriptions/` (fig1 v4, fig2 v2), which were checked against the code.

- `svgkit.py`: rounded boxes, wrapped text (Lato), Lucide icons, arrows.
- `fig1_pipeline.py`, `fig2_team.py`: one script per figure; edit coordinates or labels and rerun.
- `icons/`: Lucide icons, lucide-static 0.460.0 (ISC licence).
- `out/`: `fig*.svg`, `fig*.pdf` (vector, fonts embedded) and `fig*.png` (3x).

```bash
uv run --no-project --with cairosvg python fig1_pipeline.py
uv run --no-project --with cairosvg python fig2_team.py
```

Both canvases are 920 units wide: at the paper's 5.5 in text width, 14-unit text prints at about 6 pt.

## Variants and review (Nov 5)

- `fig1_pipeline`: five-column view, the owner's choice. `fig1b_overview`: strip + zoom, set aside by the owner.
- Tool chips follow `agent-text/tool-schemas.json` roles: Sol only = delegate, jobs, await_results, cancel (+ run, code mode); every agent = compile, goal, search, read, scratch, diagnose, ideas, card (+ patterns with cards).
- An independent Opus review checked all three against the code. Fixed from it: Lean service checks only each new best on
  all toolchains; islands end after 4 turns without a new best (`island_stale_turns`); merges start on new record nodes
  (`_merge_auto_nodes`); tool names `search` and `patterns`; Sol's compile path; minimum text 13 units (about 5.6 pt).

Draft captions:

- Fig 1b: The harness turns one benchmark row into one checked proof in five stages; stage 4 is enlarged below. Inside a
  run, the packet is Sol's first message, Sol delegates jobs to four DeepSeek worker slots plus a merge slot, and every
  agent compiles through one shared Lean service, which checks each new best on every listed toolchain. Nodes go into a
  shared graph, its best portable node becomes result.json, and one spend total stops the run.
- Fig 2: The team inside one run. Sol delegates trim, island (token, heartbeat or family), proof, step and merge jobs;
  Sol and the workers compile through the shared Lean service and get a verdict back. The harness records measured
  results, shows Sol its portfolio and gaps, starts a job when a gap stays open for 5 requests, starts a merge when jobs
  have new record nodes, and ends an island after 4 turns without a new best.
