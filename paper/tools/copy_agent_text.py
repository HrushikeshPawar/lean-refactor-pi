"""Copy the role files of agent-text/ for Appendix D, wrapped at 100 columns. Only line breaks change.

Usage: python paper/tools/copy_agent_text.py   (writes paper/figures/agent-text/*)
"""
import pathlib
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = ["skill/SKILL.md", "skill/lean-facts.md", "packet/team.md", "packet/worker.md", "packet/trim.md",
         "packet/island_tokens.md", "packet/island_heartbeats.md", "packet/island.md", "packet/merge.md"]
OUT = ROOT / "paper/figures/agent-text"

for name in FILES:
    src = (ROOT / "agent-text" / name).read_text()
    lines = []
    for line in src.splitlines():
        lines += textwrap.wrap(line, 100, break_long_words=False, break_on_hyphens=False) or [""]
    dst = OUT / name.replace("/", "-")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(lines) + "\n")
    assert " ".join(src.split()) == " ".join(dst.read_text().split()), name  # same words, same order
    print(dst.relative_to(ROOT), len(lines))
