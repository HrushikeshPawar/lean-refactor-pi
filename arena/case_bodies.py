"""Pure measurement of a proof's case branches: how many, how many differ once names are ignored, and how many differ
in what they do: their tactics and the named facts they use, at any nesting and in any order."""

from __future__ import annotations

import re

_START = re.compile(r"^(?:·|\.(?=\s)|case\b|next\b|\|)")
_CASE_HEAD = re.compile(r"^(?:case\s+\S+|next)((?:\s+[^\s=]+)*)\s*=>")
_BINDER = re.compile(r"\b(?:obtain|rcases|rintro|intro|have|rename_i|fun)\b([^:\n]*?)(?::=|:|=>|\bwith\b|$)")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_'.]*")
_FACT = re.compile(r"\.?[A-Za-z_][A-Za-z0-9_'.]*")
# A branch's lead-in: a bullet, or `|` with the match pattern before `=>` when there is one (a `first | tactic`
# alternative has none, and an `=>` after `fun` or inside parentheses belongs to the body).
_PATTERN = re.compile(r"^(?:[·.]|\|(?:(?:(?!\bfun\b)[^=()\n])*=>)?)\s*")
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


def _does(block: list[str]) -> tuple:
    """What a branch does: its tactic and number of words per line, in order, and the named facts it uses (constants, `.constructor`
    shorthands, dotted names), as a multiset. Hypothesis names and argument order drop out, so two branches written for
    mirrored orientations of one case match."""
    body = [line.strip() for line in block[1:]]
    head = block[0].lstrip()
    match = _CASE_HEAD.match(head)
    first = head[match.end():] if match else _PATTERN.sub("", head)
    lines = [line for line in (first.strip(), *body) if line]
    facts = sorted(word for line in lines for word in _FACT.findall(line)
                   if word.strip("._") and (word.startswith(".") or "." in word or "_" in word or word[:1].isupper()))
    return tuple((line.split()[0], len(_FACT.findall(line))) for line in lines), tuple(facts)


def case_bodies(proof: str) -> tuple[int, int, int]:
    """(count, distinct, kinds): case branches in runs of 2+ siblings; how many differ after whitespace and hypothesis
    names (names bound inside the branch) are normalised, per run; and how many differ in what they do (see _does)
    across the whole proof, whichever run or nesting level they sit in."""
    total = 0
    distinct = 0
    kinds = set()
    for run in _blocks(proof.splitlines()):
        total += len(run)
        distinct += len({_normal(block) for block in run})
        kinds |= {_does(block) for block in run}
    return total, distinct, len(kinds)
