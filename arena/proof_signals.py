"""Named, measured conditions on a proof's shape; a card whose `proof_signals` lists a fired signal is pushed first.

`signals(proof, costs)` returns the fired names, most specific first (SPECIFICITY order). `costs` is the proof's
(step text, heartbeats) rows when the price table has them; the cost signals need it and stay silent without."""

from __future__ import annotations

import itertools
import re
from collections import Counter

from arena.case_bodies import _CASE_HEAD, _PATTERN, _blocks, case_bodies

# Most specific first: a rare, exact shape before a common one.
SPECIFICITY = (
    "same_move_branches", "chained_combinators", "wrapper_have", "have_rewrite_only", "shared_branch_prefix", "costly_aesop",
    "grind_options", "costly_grind", "costly_simp_all", "costly_decide", "costly_norm_num", "costly_closer", "by_simp_witness", "repeated_rewrite",
    "repeated_term", "long_simp_list", "have_chain", "long_calc", "parallel_bullets", "semicolon_chains", "single_use_have",
)
CLOSERS = frozenset({"simp", "simp_all", "grind", "aesop", "omega", "nlinarith", "linarith", "norm_num", "decide"})
DOMINANT_SHARE = 0.4  # a closer step spends at least this share of the proof's heartbeats
REPEATED_BRANCHES = 3  # branches that repeat another branch's move; fires on 6 of the 15 references
_HAVE = re.compile(r"^(\s*)have\s+([A-Za-z][\w']*)\b")
_REWRITE = re.compile(r"\brw\s*\[[^\]\n]*\]")
LONG_SIMP_LIST = 4  # lemmas in one simp list
REPEATED_TERM = 3  # times one parenthesised term of REPEATED_TERM_LENGTH characters is written
REPEATED_TERM_LENGTH = 12
_SIMP_LIST = re.compile(r"\bsimp\w*(?:\s+only)?\s*\[([^\]\n]*)\]")
_TERM = re.compile(r"\([^()\n]{%d,}\)" % REPEATED_TERM_LENGTH)
_WITNESS = re.compile(r"(?:,\s*|\(\s*)by\s+(?:simp|decide)\s*(?:[⟩),]|$)", re.M)
_GRIND_OPTIONS = re.compile(r"\bgrind\s*(?:[-+]\w|only\b|\()")  # grind with an option, a restricted list or a config
_SEMICOLON = re.compile(r"(?<!<);(?!>)")
_CALC_STEP = re.compile(r"(?m)^\s*_\s*[=≤<≥>]")


def _haves(lines: list[str]) -> list[tuple[int, int, str, int]]:
    """(line, indent, name, end line) of each named `have`, with its deeper-indented continuation lines."""
    found = []
    for i, line in enumerate(lines):
        match = _HAVE.match(line)
        if not match:
            continue
        end = i + 1
        while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > len(match[1])):
            end += 1
        found.append((i, len(match[1]), match[2], end))
    return found


def _uses(proof: str, name: str) -> list[str]:
    """The proof lines that mention the name, the declaring line left out."""
    word = re.compile(rf"(?<![\w'.]){re.escape(name)}(?![\w'])")
    return [line for line in proof.splitlines() if word.search(line)][1:]


def _single_use(proof: str, lines: list[str]) -> list[tuple[int, int, str, int, str]]:
    """The haves whose name is mentioned on exactly one later line, with that line."""
    found = []
    for line, indent, name, end in _haves(lines):
        used = _uses(proof, name)
        if len(used) == 1:
            found.append((line, indent, name, end, used[0]))
    return found


def _chain(single: list[tuple[int, int, str, int, str]]) -> int:
    """The longest run of single-use haves that follow one another at one indent."""
    best = run = 1 if single else 0
    for before, after in itertools.pairwise(single):
        run = run + 1 if after[0] == before[3] and after[1] == before[1] else 1
        best = max(best, run)
    return best


def _wrapper_have(lines: list[str]) -> bool:
    """The proof ends with `exact h` on a `have h : ..` of at least three lines at the same indent: the body sits in a wrapper."""
    rows = [i for i, line in enumerate(lines) if line.strip()]
    last = re.match(r"(\s*)exact\s+([A-Za-z][\w']*)\s*$", lines[rows[-1]]) if rows else None
    return bool(last) and any(
        name == last[2] and indent == len(last[1]) and end == rows[-1] and end - line >= 3
        for line, indent, name, end in _haves(lines))


def _closer(text: str) -> str:
    """The head of the last tactic of a step."""
    tail = re.split(r"<;>|;|\bby\b|·", text.strip().splitlines()[-1])[-1].split()
    return tail[0] if tail else ""


def _first_statement(block: list[str]) -> str:
    head = block[0].lstrip()
    match = _CASE_HEAD.match(head)
    first = head[match.end():] if match else _PATTERN.sub("", head)
    return " ".join(first.split(";")[0].split())


def signals(proof: str, costs: list[tuple[str, float]] | None = None) -> list[str]:
    lines = proof.splitlines()
    fired = set()
    count, distinct, kinds = case_bodies(proof)
    if kinds < distinct and count - kinds >= REPEATED_BRANCHES:
        fired.add("same_move_branches")
    if any(line.count("<;>") >= 2 for line in lines):
        fired.add("chained_combinators")
    if _wrapper_have(lines):
        fired.add("wrapper_have")
    single = _single_use(proof, lines)
    if len(single) >= 2:
        fired.add("single_use_have")
    if _chain(single) >= 3:
        fired.add("have_chain")
    if any(re.search(rf"\brw\s*\[[^\]]*(?<![\w'.]){re.escape(name)}(?![\w'])", used) for *_, name, _end, used in single):
        fired.add("have_rewrite_only")
    if any(n >= 3 for n in Counter(" ".join(m.split()) for m in _REWRITE.findall(proof)).values()):
        fired.add("repeated_rewrite")
    if any(len(m.split(",")) >= LONG_SIMP_LIST for m in _SIMP_LIST.findall(proof)):
        fired.add("long_simp_list")
    if any(n >= REPEATED_TERM for n in Counter(" ".join(m.split()) for m in _TERM.findall(proof)).values()):
        fired.add("repeated_term")
    if _GRIND_OPTIONS.search(proof):
        fired.add("grind_options")
    if _WITNESS.search(proof):
        fired.add("by_simp_witness")
    if any(len(_SEMICOLON.findall(line)) >= 2 for line in lines):
        fired.add("semicolon_chains")
    if len(_CALC_STEP.findall(proof)) >= 4:
        fired.add("long_calc")
    for run in _blocks(lines):
        if len(run) >= 3 and all(len(block) == 1 for block in run) and len({_first_statement(b).split(" ")[0] for b in run}) == 1:
            fired.add("parallel_bullets")
        firsts = Counter(_first_statement(block) for block in run if len(block) > 1 or ";" in block[0])
        if any(n >= 3 and re.match(r"(?:rw|simp|norm_num)\b", first) for first, n in firsts.items()):
            fired.add("shared_branch_prefix")
    total = sum(hb for _text, hb in costs or ())
    if len(costs or ()) >= 2 and total > 0:
        text, hb = max(costs, key=lambda row: row[1])
        if hb >= DOMINANT_SHARE * total and _closer(text) in CLOSERS:
            fired |= {"costly_closer", f"costly_{_closer(text)}"}
    return [name for name in SPECIFICITY if name in fired]
