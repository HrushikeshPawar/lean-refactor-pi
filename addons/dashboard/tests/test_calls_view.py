"""Smoke test for the tool-call view (graph_viewer/calls.js): runs the parser under node on a reply with
warnings, errors with goal states and heartbeat split lines."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "arena_dashboard" / "graph_viewer"
FIXTURE = Path(__file__).parent / "fixtures" / "reply_split.txt"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_reply_keeps_every_line_and_recognises_severity_and_split_lines():
    script = (
        "const v=require(process.argv[1]);const t=require('fs').readFileSync(process.argv[2],'utf8');"
        "const rows=v.parse(t);const html=v.replyHtml(t);"
        "console.log(JSON.stringify({rows:rows.map(r=>[r.kind,r.text,r.split&&r.split.parts.length]),bars:(html.match(/class=\"sbar\"/g)||[]).length}));"
    )
    out = subprocess.run(["node", "-e", script, str(VIEWER / "calls.js"), str(FIXTURE)], capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    raw = FIXTURE.read_text()
    assert "\n".join(text for _, text, _ in got["rows"]) == raw
    kinds = {text.split(" ")[0]: kind for kind, text, _ in got["rows"]}
    assert kinds["n7.w1"] == "warning" and kinds["n7.e1"] == "error" and kinds["Goal:"] == "goal"
    assert [k for k, t, _ in got["rows"] if t.startswith("line 25")] == ["warning"]
    assert [parts for kind, _, parts in got["rows"] if kind == "split"] == [4, 2]
    assert got["bars"] == 2
