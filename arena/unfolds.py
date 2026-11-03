"""Lean's own unfold counters for the costliest steps of a proof.

Each chosen step is compiled once with `set_option diagnostics true in` in front of it, and the counters Lean
prints for that step are parsed: what the kernel and the elaborator unfolded, which instances and simp lemmas
were used or tried, and grind's own e-matching and application counts. One step per compile, because the
diagnostics blocks carry no source position. The counted run is scratch only; candidates never carry the option.
"""

from __future__ import annotations

import re

from arena import text as agent_text
from arena.engine import _TIME_CAP, candidate_file, measure_version, problem, run_lean

# not-model-facing: Lean diagnostics markup.
_DIAG_HEAD = re.compile(r"^\[(diag|grind)\] Diagnostics\s*$")
_SECTION = re.compile(r"^\s*\[(\w+)\] ([^↦]+?)(?: \(max: \d+, num: \d+\))?:?\s*$")
_ITEM = re.compile(r"^\s*\[(\w+)\] (\S+) ↦ (\d+)(\s*❌)?")
_SECTIONS = {
    ("kernel", "unfolded declarations"): "kernel",
    ("reduction", "unfolded declarations"): "reduction",
    ("reduction", "unfolded reducible declarations"): "reduction",
    ("reduction", "unfolded instances"): "reduction",
    ("type_class", "used instances"): "instances",
    ("simp", "used theorems"): "simp_used",
    ("simp", "tried theorems"): "simp_tried",
    ("def_eq", "heuristic for solving `f a =?= f b`"): "unifier",
    ("thm", "E-Matching instances"): "grind_matches",
    ("app", "Applications"): "grind_apps",
    ("split", "Case splits"): "grind_splits",
}
# not-model-facing: generic plumbing every reduction goes through; summed into one count instead of listed.
PLUMBING = frozenset(
    {
        "Decidable.casesOn",
        "Decidable.rec",
        "Bool.rec",
        "Bool.casesOn",
        "List.rec",
        "List.casesOn",
        "Nat.rec",
        "Nat.casesOn",
        "Option.rec",
        "Option.casesOn",
        "Prod.rec",
        "Prod.casesOn",
        "Eq.rec",
        "Eq.ndrec",
        "Eq.ndrecOn",
        "outParam",
        "OfNat.ofNat",
        "instOfNatNat",
        "PSigma.fst",
        "PSigma.snd",
        "Prod.fst",
        "Prod.snd",
        "Subtype.val",
        "inferInstance",
        "inferInstanceAs",
        "cond",
        "cond.match_1",
        "and",
        "or",
        "not",
        "Bool.and.match_1",
        "Bool.and'",
        "decide",
        "instDecidableEqBool",
        "Bool.decEq",
        "Bool.decEq.match_1",
        "List.brecOn",
        "List.brecOn.go",
        "Nat.decEq",
        "Nat.decEq.match_1",
        "instDecidableEqNat",
    }
)


def wrap(proof: str, line: int, column: int, threshold: int) -> str:
    """The proof with the diagnostics options in front of the tactic that starts at 1-based `line`, `column`."""
    lines = proof.split("\n")
    target = lines[line - 1]
    prefix = f"set_option diagnostics true in set_option diagnostics.threshold {threshold} in "
    lines[line - 1] = target[:column] + prefix + target[column:]
    return "\n".join(lines)


def parse(output: str) -> dict[str, dict[str, int]]:
    """All counters in the output, summed per section and declaration."""
    counts: dict[str, dict[str, int]] = {}
    inside = False
    section = None
    for raw in output.splitlines():
        if _DIAG_HEAD.match(raw.strip()):
            inside, section = True, None
            continue
        if not inside:
            continue
        if not raw.startswith(" "):
            inside, section = False, None
            continue
        item = _ITEM.match(raw)
        if item and section:
            bucket = counts.setdefault(section, {})
            bucket[item.group(2)] = bucket.get(item.group(2), 0) + int(item.group(3))
            continue
        head = _SECTION.match(raw)
        if head:
            section = _SECTIONS.get((head.group(1), head.group(2).strip()))
    return counts


def shown(counts: dict[str, int], limit: int) -> tuple[list[tuple[str, int]], int]:
    """The `limit` largest row-specific counts, and the summed count of generic plumbing."""
    plumbing = sum(value for name, value in counts.items() if name in PLUMBING)
    specific = sorted(((n, v) for n, v in counts.items() if n not in PLUMBING), key=lambda item: -item[1])
    return specific[:limit], plumbing


class UnfoldsTimeout(ValueError):
    """The counted run did not finish. Not a property of the proof, so callers never cache it."""


def chosen(entries: list[dict]) -> list[dict]:
    """The costliest tactic steps worth one counted compile each: at most `unfolds_steps_max`, and only those
    carrying at least `unfolds_min_share_pct` of the proof's heartbeats."""
    numbers = agent_text.numbers()
    floor = float(numbers["unfolds_min_share_pct"])
    ranked = sorted((e for e in entries if e.get("kind") == "tactic"), key=lambda e: -e["self_hb"])
    picked = [e for e in ranked if e.get("share_pct", 100) >= floor]
    return (picked or ranked[:1])[: int(numbers["unfolds_steps_max"])]


def step_counts(name: str, proof: str, steps: list[dict], lane: str = "model") -> list[dict]:
    """Counters for each step (`proof_line`, `column`, `self_hb` from the proof's normal profile).

    The counted run gets its own limit, `unfolds_lean_timeout_seconds`, because the steps it exists for are the
    heaviest ones; an enclosing `lean_time_cap` still bounds it."""
    row = problem(name)
    version, commit = measure_version(row)
    numbers = agent_text.numbers()
    limit = int(numbers["unfolds_lean_timeout_seconds"])
    cap = _TIME_CAP.get()
    if cap is not None:
        limit = min(limit, cap)
    lines = proof.split("\n")
    results = []
    for step in steps:
        wrapped = wrap(proof, step["proof_line"], step["column"], int(numbers["unfolds_threshold"]))
        built = candidate_file(row, wrapped, version, commit)
        ran = run_lean(row, built["path"], built["text"], timeout=limit, prefix_end=built["head"], lane=lane)
        if ran is None:
            raise UnfoldsTimeout(agent_text.render("messages/errors.profile_timeout"))
        returncode, output = ran
        if returncode != 0:
            detail = next((line for line in output.splitlines() if "error" in line), output[:160]) or "no output"
            raise ValueError(agent_text.render("messages/errors.profile_compile_failed", detail=detail[:200]))
        results.append(
            {
                "proof_line": step["proof_line"],
                "head": lines[step["proof_line"] - 1].strip()[:40],
                "hb": step["self_hb"],
                "counts": parse(output),
            }
        )
    return results


def totals(steps: list[dict]) -> dict[str, dict[str, int]]:
    """Counters summed over steps, for comparing two proofs whose steps differ."""
    summed: dict[str, dict[str, int]] = {}
    for step in steps:
        for section, bucket in step["counts"].items():
            target = summed.setdefault(section, {})
            for decl, value in bucket.items():
                target[decl] = target.get(decl, 0) + value
    return summed


def changes(before: dict[str, dict[str, int]], after: dict[str, dict[str, int]], limit: int) -> list[tuple]:
    """The largest per-declaration count changes from `before` to `after`, as (section, decl, before, after)."""
    rows = [
        (section, decl, before.get(section, {}).get(decl, 0), after.get(section, {}).get(decl, 0))
        for section in sorted(set(before) | set(after))
        for decl in set(before.get(section, {})) | set(after.get(section, {}))
        if decl not in PLUMBING
    ]
    rows = [row for row in rows if row[2] != row[3]]
    return sorted(rows, key=lambda row: -abs(row[3] - row[2]))[:limit]
