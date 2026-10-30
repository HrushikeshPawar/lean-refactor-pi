"""Tests for the tool-call view (graph_viewer/calls.js), run under node: the `diagnose` reply with its percent shares,
a compile reply with warnings and errors, and a diagnose reply that has no breakdown."""

import html as htmllib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "arena_dashboard" / "graph_viewer"
FIXTURES = Path(__file__).parent / "fixtures"
NOTE = "Shares come from a slower traced run"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def view(path: Path, call: dict | None = None) -> dict:
    script = (
        "const v=require(process.argv[1]);const t=require('fs').readFileSync(process.argv[2],'utf8');"
        "const call=JSON.parse(process.argv[3]);"
        "console.log(JSON.stringify({rows:v.parse(t).map(r=>[r.kind,r.text,r.split?r.split.parts.map(p=>[p.label,p.pct]):null]),"
        "html:v.replyHtml(t),call:call?v.html(call):null}));"
    )
    out = subprocess.run(
        ["node", "-e", script, str(VIEWER / "calls.js"), str(path), json.dumps(call)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def dom_lines(html: str) -> list[str]:
    """The text of every `.cl-t` element, with inline tags removed and entities decoded."""
    return [htmllib.unescape(re.sub(r"<[^>]+>", "", cell)) for cell in re.findall(r'<span class="cl-t">(.*?)</span>', html)]


def test_diagnose_reply_draws_each_split_from_its_percent_shares():
    path = FIXTURES / "reply_split.txt"
    text = path.read_text()
    got = view(path, call={"name": "diagnose", "tool_call_id": "call_1", "args": {}, "delivered": text})

    assert "\n".join(t for _, t, _ in got["rows"]) == text
    assert dom_lines(got["html"]) == text.split("\n")
    kinds = [kind for kind, _, _ in got["rows"]]
    assert kinds[1] == "splithead" and kinds[-1] == "note"
    assert [t for _, t, _ in got["rows"] if t.startswith(NOTE)] == [got["rows"][-1][1]]
    shares = [parts for kind, _, parts in got["rows"] if kind == "split"]
    assert shares == [
        [["unify", 64], ["reduction", 21], ["elab", 12], ["instances", 2]],
        [["unify", 61], ["reduction", 17], ["instances", 14], ["elab", 8]],
        [["unify", 60], ["reduction", 22], ["elab", 15], ["instances", 3]],
    ]
    assert got["html"].count('class="sbar"') == 3
    assert re.findall(r'data-flex="(\d+)"', got["html"])[:4] == ["64", "21", "12", "2"]
    assert re.search(r'<div class="cl k-note"[^>]*><span class="cl-t">' + NOTE, got["html"])
    assert "diagnose" in got["call"]


def test_compile_reply_keeps_every_line_and_recognises_severity():
    path = FIXTURES / "reply_compile.txt"
    text = path.read_text()
    got = view(path)

    assert "\n".join(t for _, t, _ in got["rows"]) == text
    assert dom_lines(got["html"]) == text.split("\n")
    kinds = {t.split(" ")[0]: kind for kind, t, _ in got["rows"]}
    assert kinds["n7.w1"] == "warning" and kinds["n7.e1"] == "error" and kinds["Goal:"] == "goal"
    assert [k for k, t, _ in got["rows"] if t.startswith("line 25")] == ["warning"]
    assert [k for k, t, _ in got["rows"] if t.startswith("(+2 more")] == ["warning"]
    assert got["html"].count('class="sbar"') == 0


def test_reply_without_breakdown_draws_no_bar(tmp_path):
    text = "## Result\nn1: where the own heartbeats of its costliest steps go.\nThe traced run gave no breakdown for these steps."
    path = tmp_path / "no_breakdown.txt"
    path.write_text(text)
    got = view(path)

    assert [kind for kind, _, _ in got["rows"]] == ["head", "splithead", "text"]
    assert got["html"].count('class="sbar"') == 0
    assert dom_lines(got["html"]) == text.split("\n")
