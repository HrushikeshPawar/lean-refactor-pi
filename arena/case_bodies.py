"""Pure measurement of a proof's case branches: how many, and how many differ once names are ignored."""

from __future__ import annotations

import re

_START = re.compile(r"^(?:·|\.(?=\s)|case\b|next\b|\|)")
_CASE_HEAD = re.compile(r"^(?:case\s+\S+|next)((?:\s+[^\s=]+)*)\s*=>")
_BINDER = re.compile(r"\b(?:obtain|rcases|rintro|intro|have|rename_i|fun)\b([^:\n]*?)(?::=|:|=>|\bwith\b|$)")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_'.]*")
_KEEP = {"rfl", "_", "fun", "with", "obtain", "rcases", "rintro", "intro", "have", "rename_i"}


def _blocks(lines: list[str]) -> list[list[list[str]]]:
    """Runs of sibling branch blocks (same indent, back to back, a branch line starting each); a run has 2+ blocks."""
    runs: list[list[list[str]]] = []
    current: list[list[str]] = []
    indent = -1

    def close() -> None:
        nonlocal current
        if len(current) >= 2:
            runs.append(current)
        current = []

    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        depth = len(line) - len(line.lstrip())
        if _START.match(line.lstrip()) and (depth == indent or not current):
            block = [line]
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > depth):
                block.append(lines[j])
                j += 1
            current.append(block)
            runs.extend(_blocks(block[1:]))
            indent = depth
            i = j
        else:
            close()
            indent = -1
            i += 1
    close()
    return runs


def _normal(block: list[str]) -> str:
    head = block[0].lstrip()
    bound: list[str] = []
    match = _CASE_HEAD.match(head)
    if match:
        bound += match.group(1).split()
        body = [head[match.end():], *block[1:]]
    else:
        body = [re.sub(r"^(?:·|\.|\|)\s*", "", head), *block[1:]]
    text = " ".join(" ".join(body).split())
    for found in _BINDER.finditer(text):
        bound += [word for word in _IDENT.findall(found.group(1)) if word not in _KEEP and not word.startswith(".")]
    names = {word: f"#{n}" for n, word in enumerate(dict.fromkeys(bound))}
    return _IDENT.sub(lambda m: names.get(m.group(0), m.group(0)), text)


def case_bodies(proof: str) -> tuple[int, int]:
    """(count, distinct): case branches in runs of 2+ siblings, and how many differ after whitespace and
    hypothesis names (names bound inside the branch) are normalised."""
    total = 0
    distinct = 0
    for run in _blocks(proof.splitlines()):
        total += len(run)
        distinct += len({_normal(block) for block in run})
    return total, distinct
