"""Documentation checks: shell examples in the README and how-to guides name real commands and options, and
docs/reference/cli.md matches the generated help."""

from __future__ import annotations

import importlib
import importlib.util
import re
import shlex
from functools import cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = {
    "arena": "arena.cli",
    "arena-dashboard": "arena_dashboard.cli",
    "arena-langfuse": "arena_langfuse.cli",
    "arena-legacy-runs": "arena_legacy_runs.cli",
    "arena-lean-bench": "arena_lean_bench.cli",
    "arena-check": "arena_check.cli",
    "arena-hybrids": "arena_hybrids.cli",
    "accounts": "arena_accounts.cli",
}
FENCE = re.compile(r"^\s*```(\w*)\s*$")
SHELL_LANGS = {"", "sh", "bash", "shell", "console", "zsh"}
OPERATORS = {"|", "||", "&&", ";", ">", ">>", "<", "&", "2>&1"}


def doc_files() -> list[Path]:
    files = [ROOT / "README.md", ROOT / "REPRODUCE.md", *sorted((ROOT / "docs" / "how-to").glob("*.md"))]
    return [path for path in files if path.is_file()]


def shell_lines(path: Path) -> list[str]:
    """Logical lines of every fenced shell block, with backslash continuations joined."""
    lines, inside, language, pending = [], False, "", ""
    for raw in path.read_text().splitlines():
        fence = FENCE.match(raw)
        if fence:
            inside = not inside
            language = fence.group(1).lower()
            pending = ""
            continue
        if not inside or language not in SHELL_LANGS:
            continue
        line = raw.strip()
        if line.endswith("\\"):
            pending += line[:-1] + " "
            continue
        line = (pending + line).strip()
        pending = ""
        if line:
            lines.append(line.removeprefix("$ ").strip())
    return lines


def invocation(line: str) -> tuple[str, list[str]] | None:
    """(entry, arguments) for a line that runs `arena` or an addon entry point, else None."""
    try:
        words = shlex.split(line, comments=True)
    except ValueError:
        return None
    if words[:2] == ["uv", "run"]:
        words = words[2:]
    if not words or words[0] not in ENTRIES:
        return None
    arguments = []
    for word in words[1:]:
        if word in OPERATORS:
            break
        arguments.append(word)
    return words[0], arguments


def cases() -> list[tuple[str, str, tuple[str, list[str]]]]:
    return [
        (str(path.relative_to(ROOT)), line, parsed)
        for path in doc_files()
        for line in shell_lines(path)
        if (parsed := invocation(line)) is not None
    ]


@cache
def app_for(entry: str):
    return importlib.import_module(ENTRIES[entry]).app


def check(entry: str, arguments: list[str]) -> str | None:
    """A problem description, or None when the command path and every long option exist."""
    app = app_for(entry)
    words = []
    for word in arguments:
        if word.startswith("-"):
            break
        words.append(word)
    chain, apps, rest = app.parse_commands(words)
    target = apps[-1]
    if rest and target.default_command is None:
        return f"unknown subcommand {rest[0]!r} after {' '.join([entry, *chain])!r}"
    known = {"--help", "-h", "--version"}
    if target.default_command is not None:
        for argument in target.assemble_argument_collection():
            known.update(argument.names)
            known.update(argument.negatives)
    for word in arguments:
        if word.startswith("--") and word.split("=", 1)[0] not in known:
            return f"unknown option {word.split('=', 1)[0]!r} for {' '.join([entry, *chain])!r}"
    return None


@pytest.mark.parametrize(("file", "line", "parsed"), cases(), ids=lambda value: value if isinstance(value, str) else "")
def test_documented_command_exists(file, line, parsed):
    entry, arguments = parsed
    assert check(entry, arguments) is None, f"{file}: {line}"


@pytest.mark.parametrize("entry", sorted(ENTRIES))
def test_entry_app_loads(entry):
    assert check(entry, ["--help"]) is None


def test_check_rejects_unknown_subcommand_and_option():
    assert check("arena", ["lean", "nope"]) is not None
    assert check("arena", ["run", "--no-such-option"]) is not None
    assert check("arena", ["submit", "--name", "x", "--json"]) is None


def test_cli_reference_is_current():
    spec = importlib.util.spec_from_file_location("gen_cli_docs", ROOT / "scripts" / "gen_cli_docs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (ROOT / "docs" / "reference" / "cli.md").read_text() == module.render(), (
        "docs/reference/cli.md is stale: run `uv run python scripts/gen_cli_docs.py`"
    )
