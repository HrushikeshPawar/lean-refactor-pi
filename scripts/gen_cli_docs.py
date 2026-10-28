"""Regenerate docs/reference/cli.md from the help text of the ``arena`` command tree.

Run ``uv run python scripts/gen_cli_docs.py`` to rewrite the file, or pass ``--check`` to
exit with status 1 when the committed file is out of date.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

from rich.console import Console

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "reference" / "cli.md"
WIDTH = 100
BORDER = "╭╮╰╯│─"

HEADER = """# CLI reference

This file is generated from `arena --help` and the help of every subcommand.
Regenerate it with `uv run python scripts/gen_cli_docs.py`.
Hidden commands are not listed.
"""


def plain(text: str) -> str:
    """Turn rich box drawing into plain lines: panel titles become labels, borders disappear."""
    lines = []
    for raw in text.replace("→", ">").splitlines():
        line = raw.rstrip()
        if line.startswith("╭"):
            title = line.strip(BORDER + " ")
            if title:
                lines.append(title + ":")
            continue
        if line.startswith("╰"):
            continue
        if line.startswith("│"):
            line = "  " + line.removeprefix("│").removesuffix("│").rstrip()
        lines.append(line.rstrip())
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def help_text(app, tokens: list[str]) -> str:
    console = Console(width=WIDTH, file=io.StringIO(), force_terminal=False, color_system=None, legacy_windows=False)
    app.help_print(tokens, console=console)
    return plain(console.file.getvalue())


def walk(app, tokens: list[str]):
    yield tokens
    for name in list(app):
        if name.startswith("-"):
            continue
        child = app[name]
        if not child.show:
            continue
        yield from walk(child, [*tokens, name])


def render() -> str:
    from arena.cli import app

    parts = [HEADER]
    for tokens in walk(app, []):
        title = " ".join(["arena", *tokens])
        depth = "##" if len(tokens) < 2 else "###"
        parts.append(f"{depth} `{title}`\n\n```text\n{help_text(app, tokens)}\n```\n")
    return "\n".join(parts)


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        return 0 if OUTPUT.read_text() == text else 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text)
    print(OUTPUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
