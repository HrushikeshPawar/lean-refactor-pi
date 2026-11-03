"""Find what is already provisioned (toolchains, built workspaces) before building anything.

Existing Lean projects can live outside `workspaces/`: point `ARENA_WORKSPACES_DIR` (or
`arena provision --workspaces-dir`) at a directory holding them (several: separate with ':').
A copy qualifies when its git HEAD is the pinned commit and the row's module is built in it.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from arena import environments

ENV_VAR = "ARENA_WORKSPACES_DIR"
HINT = "set ARENA_WORKSPACES_DIR=/path/to/your/lean/projects to reuse existing builds"


def extra_roots(option: str | None = None) -> list[Path]:
    """Directories to search beside `workspaces/`: the option, then the environment variable."""
    raw = ":".join(part for part in (option, os.environ.get(ENV_VAR)) if part)
    return [Path(p).expanduser() for p in raw.split(":") if p]


def installed_toolchains() -> set[str]:
    """Versions elan has (`v4.30.0`), or an empty set when elan cannot answer."""
    try:
        done = subprocess.run(["elan", "toolchain", "list"], text=True, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.split()[0].split(":", 1)[-1] for line in done.stdout.splitlines() if line.strip()}


def locate(source: str, step: dict, roots: list[Path], built) -> Path | None:
    """First directory under `roots` checked out at the step's commit with its module built."""
    for root in roots:
        try:
            path = environments.resolve(source, step["version"], step["commit"], root)
        except (FileNotFoundError, OSError):
            continue
        if built({**step, "worktree": path}):
            return path
    return None


def register(step: dict, found: Path) -> bool:
    """Link `workspaces/<source>-<version>` to an external copy; True when a link was made."""
    target = step["worktree"]
    if target.exists() or target.is_symlink() or found.resolve() == target.resolve():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(found.resolve(), target_is_directory=True)
    return True


def report(work: list[tuple[dict, dict]], roots: list[Path], built, link: bool = False) -> tuple[list[str], list[tuple[dict, dict]]]:
    """Table lines and the work still to build. With `link`, external copies get registered."""
    own = environments.WORKSPACES
    have = installed_toolchains()
    table: dict[tuple[str, str, str, str], int] = {}
    todo, seen = [], set()
    for row, step in work:
        key = (step["worktree"], step["module"])
        if key in seen:
            continue
        seen.add(key)
        tool = "toolchain ok" if step["version"] in have else "toolchain MISSING"
        if built(step):
            where = "found at " + str(step["worktree"].resolve())
        else:
            path = locate(row['source'], step, [own, *roots], built)
            if path is not None:
                where = "found at " + str(path) + (" (linked)" if link and register(step, path) else "")
            else:
                where = "MISSING"
                todo.append((row, step))
        cell = (row["source"], step["version"], tool, where)
        table[cell] = table.get(cell, 0) + 1
    lines = [f"{s:<12} {v:<14} {t:<18} {w}  ({n} module{'s' * (n > 1)})" for (s, v, t, w), n in sorted(table.items())]
    return lines, todo
