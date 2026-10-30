"""Export a self-contained, static snapshot of an Arena candidate graph."""

from __future__ import annotations

import json
from pathlib import Path

from arena.engine import RUNS_ROOT
from arena_dashboard.serve import graph_payload

ASSETS = Path(__file__).resolve().parent / "graph_viewer"


def build_snapshot(run_id: str, output: Path) -> Path:
    payload = graph_payload(run_id)
    markup = (ASSETS / "index.html").read_text()
    style = (ASSETS / "style.css").read_text()
    script = "\n".join((ASSETS / name).read_text() for name in ("highlight.js", "calls.js", "popup.js", "ideas.js", "app.js"))
    ideas_style = (ASSETS / "ideas.css").read_text()
    markup = markup.replace('  <link rel="stylesheet" href="ideas.css">\n', "")
    for name in ("highlight.js", "popup.js", "ideas.js"):
        markup = markup.replace(f'  <script src="{name}" defer></script>\n', "")
    markup = markup.replace('<link rel="stylesheet" href="style.css">', f"<style>{style}\n{ideas_style}</style>")
    embedded = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    markup = markup.replace(
        '<script src="app.js" defer></script>',
        f"<script>window.GRAPH_SNAPSHOT={embedded};</script>\n<script>{script}</script>",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(markup)
    temporary.replace(output)
    return output


def execute(run_id: str, output: Path | None = None) -> int:
    destination = output or RUNS_ROOT / "analysis" / f"{run_id}-graph.html"
    print(build_snapshot(run_id, destination))
    return 0
