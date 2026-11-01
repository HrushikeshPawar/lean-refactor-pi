"""The idea board: ideas derived from the run's history, and what each actor reads from it.

Only the harness keeps the books. The model names (an `idea` on a compile, a scratch or a message to a job; a
delegation's task is a label); `derive` makes the ideas (I1, I2, ...) and gives every attempt call exactly one,
deterministically, from the history alone. An idea has a kind (structure, step, tighten, merge), an owner (Sol or a
job), a measure (tokens or heartbeats for an axis island, score otherwise), its best, its attempt calls and a status:
proposed, trying, promising, in_best, refuted (`idea_refuted_attempts` calls without a gain) or parked (its job was
cancelled). `build_rows` still derives one row per graph edge (the change one attempt made, its measured effect and
outcome) as the evidence; a step-signature dead end is kept only for step and tighten ideas.

Each actor reads its own view, delta-only through its delivery state (a line counts as sent only when shown; lines
over `idea_push_lines` wait for the next turn): Sol the portfolio of structure ideas, the gaps (see `gaps`), the
costliest steps nobody tried and refuted ideas; trim the newest best and what others gained or lost on steps; merge
per goal of the run best the cheapest closing among the structures' best nodes; every island its own best against the
run's best on its measure, a line when it is exhausted, and the structures already compiled (a structure is a proof
signature, see shape_of, never an agent's label; a label is only its gloss).
The `ideas` tool gives the whole view, or one idea or step. Wording lives in agent-text/replies/ideas.yaml.
"""

from __future__ import annotations

import difflib
import fcntl
import hashlib
import itertools
import json
import os
import re
import time
from contextlib import contextmanager, suppress
from pathlib import Path

from arena import campaign, text
from arena.graph import Graph
from arena.run_control import committed_history, committed_operation_ids, published_history

FILE = "ideas.jsonl"
LOCK = "ideas.lock"
SEP = "; "
# Heartbeats per token, the exchange the run report uses, ranks a gain on both axes.
HB_PER_TOKEN = 3.4
_TACTIC_WORDS = (
    "simp_all", "simp only", "simp?", "simp", "rw", "conv_lhs", "conv_rhs", "module", "ring", "abel", "linarith", "omega",
    "calc", "have", "let", "show", "exact", "apply", "refine", "dsimp", "unfold", "change", "suffices", "nth_rewrite",
    "congr", "ext", "intro", "by_cases", "rcases", "obtain", "induction", "aesop", "grind", "decide", "norm_num",
    "field_simp", "linear_combination",
)
_TACTICS = re.compile(r"\b(" + "|".join(re.escape(word) for word in _TACTIC_WORDS) + r")(?![\w?])")
_NODE_REF = re.compile(r"(?:\s+(?:on|from|to|of|at|than|vs|with))?\s+n\d+(?:\.h\d+)?\b")  # log: matches node ids
_ERROR_PREFIX = re.compile(r"^line \d+ \(proof line \d+\): ")  # log: matches Lean headline text


def _render(key: str, **values) -> str:
    return text.render(f"replies/ideas.{key}", **values)


def _heads(steps: list) -> set[str]:
    """The tactic words used in these steps."""
    return {word for step in steps for word in _TACTICS.findall(step.text)}




# Top-level tactics that shape a proof: they introduce goals or hypotheses, or split and organise the proof. Every
# other head (rewriting, simplification, closing, goal bookkeeping such as case blocks, `all_goals` or `sorry`) is
# detail of a structure, not a different one. Lean tactic classes only, nothing theorem-specific.
_STRUCTURAL = frozenset({
    "intro", "intros", "rintro", "have", "obtain", "rcases", "cases", "cases'", "induction", "induction'", "calc",
    "refine", "constructor", "apply", "let", "letI", "haveI", "suffices", "show", "by_cases", "by_contra", "match",
    "fun", "use", "exists", "generalize", "revert", "specialize", "set", "choose", "ext", "funext", "split", "left",
    "right", "exfalso", "contrapose", "push_neg", "wlog", "trans", "symm",
})


# Structural heads that only add a local fact or name (an intermediate claim, an abbreviation, a destructuring) count
# as one kind, "claim": how many claims a proof states is detail, where it states them is structure.
_CLAIMS = frozenset({"have", "obtain", "rcases", "let", "letI", "haveI", "set", "specialize", "choose", "show"})


# Spellings of one move: an introduction is an introduction however its names are written.
_SAME_MOVE = {"intros": "intro", "rintro": "intro", "cases'": "cases", "induction'": "induction", "funext": "ext"}


def shape_of(steps: list) -> tuple[str, str]:
    """A whole proof's structure signature, (hash, text), computed by the harness from its top-level statements: the
    head words of the structural ones (`_STRUCTURAL`, claims folded to one kind), repeats collapsed, the first
    `structure_heads` kept, joined by `>`. Rewriting, closing and bookkeeping steps are detail, so polishing keeps a
    structure; a different opening organisation makes a different one. Checked on the latest run of all 15 benchmark
    theorems: 1 to 35 structures per run (most 2 to 14), against 1 to 166 when every top-level head counted."""
    heads = ["claim" if head in _CLAIMS else _SAME_MOVE.get(head, head)
             for head in ((step.text.split(None, 1) or [""])[0] for step in steps) if head in _STRUCTURAL]
    kept = [head for head, _ in itertools.groupby(heads)][: text.numbers()["structure_heads"]]
    shape = ">".join(kept)
    return hashlib.sha1(shape.encode()).hexdigest()[:8], shape


def _goal_hashes(steps: list) -> dict[str, str]:
    """Step id to a hash of the goal state before the step, for the steps whose goal the harness has recorded."""
    return {step.id: hashlib.sha1(" ".join(step.before.split()).encode()).hexdigest()[:10]
            for step in steps if step.before}


def _signed(value: int) -> str:
    return f"{value:+d}"


# --- rows ---------------------------------------------------------------------------------------------------------


def job_table(published: list[dict]) -> dict[str, dict]:
    """Job id to {label, scope, objective, actor, role, state}, labelled `jobN` in delegation order (as orchestration
    does). `state` is the job's newest assignment state."""
    jobs: dict[str, dict] = {}
    for row in published:
        if row.get("type") == "assignment_state" and row.get("job_id") in jobs:
            jobs[row["job_id"]]["state"] = row.get("state")
        if row.get("type") not in ("delegation", "job_message") or not row.get("job_id"):
            continue
        if row["type"] == "job_message" and (row["job_id"] not in jobs or row.get("disposition") != "sent"):
            continue
        job = jobs.setdefault(row["job_id"], {
            "label": f"job{len(jobs) + 1}", "scope": row.get("scope"), "objective": row.get("objective"),
            "actor": row.get("worker_actor_id"),
        })
        job["role"] = job["objective"] or ("family" if job["scope"] == "island" else job["scope"])
    return jobs


def _first_error(result: dict | None) -> str:
    compat = next(iter(((result or {}).get("compat") or {}).values()), {})
    lines = compat.get("error_headlines") or [
        str(item.get("message", "")).splitlines()[0] for item in compat.get("diagnostics") or [] if item.get("message")
    ]
    return _ERROR_PREFIX.sub("", str(lines[0]))[:120] if lines else ""


def _snippet(old: str, new: str) -> dict | None:
    """The smallest token span that differs between two step texts, as {old, new}; a pure insertion or deletion
    keeps one neighbouring token so it reads as a change. None when either side is too long."""
    before, after = old.split(), new.split()
    ops = [op for op in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes() if op[0] != "equal"]
    if not ops:
        return None
    i1, i2, j1, j2 = ops[0][1], ops[-1][2], ops[0][3], ops[-1][4]
    if i1 == i2 or j1 == j2:
        if i1 > 0:
            i1, j1 = i1 - 1, j1 - 1
        elif i2 < len(before):
            i2, j2 = i2 + 1, j2 + 1
    cut_old, cut_new = " ".join(before[i1:i2]) or "∅", " ".join(after[j1:j2]) or "∅"
    limit = text.numbers()["idea_snippet_chars"]
    return {"old": cut_old, "new": cut_new} if max(len(cut_old), len(cut_new)) <= limit else None


def _changed(parent, child) -> dict:
    """The steps that differ between a parent and its child, aligned by step hash."""
    left, right = [step.hash for step in parent.steps], [step.hash for step in child.steps]
    old: list = []
    new: list = []
    anchors: list[str] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        old += parent.steps[i1:i2]
        new += child.steps[j1:j2]
        anchors += left[i1:i2] or ["+" + (left[i1] if i1 < len(left) else "end")]
    return {"old": old, "new": new, "anchors": anchors}


def _span_hb(steps: list, profile: dict) -> int:
    """The heartbeats a set of steps spent: the profile's outermost entries that start on their lines (an entry's
    `hb` includes its children, and a calc segment's entries sit below the calc's own)."""
    lines = {number for step in steps for number in range(step.first_line, step.last_line + 1)}
    spans: dict[tuple[int, int], dict] = {}
    for entry in profile.get("entries") or []:
        if entry.get("proof_line") in lines and entry.get("hb") is not None:
            key = (entry["proof_line"], entry.get("end_proof_line", entry["proof_line"]))
            if key not in spans or entry.get("depth", 0) < spans[key].get("depth", 0):
                spans[key] = entry
    return sum(entry["hb"] for (first, last), entry in spans.items()
               if not any((a, b) != (first, last) and a <= first and last <= b for a, b in spans))


def _step_hb(parent, child, profiles: dict, change: dict) -> int | None:
    """The heartbeats the changed steps spend now minus before, from the two nodes' profiles; None without both."""
    before, after = profiles.get(parent.proof_id), profiles.get(child.proof_id)
    if not before or not after:
        return None
    return _span_hb(change["new"], after) - _span_hb(change["old"], before)


def _improves(child, parent, objective: str | None) -> bool | None:
    """True when the child beats its parent on the actor's objective; None while the child has no measure yet."""
    measure = (lambda node: getattr(node, objective)) if objective in ("tokens", "heartbeats") else None
    if measure is None:
        if child.score is None:
            return None
        return parent.score is None or child.score > parent.score + 1e-9
    if measure(child) is None:
        return None
    return measure(parent) is None or measure(child) < measure(parent)


def build_rows(history: list[dict], read_text, committed, jobs: dict[str, dict]) -> list[dict]:
    """Every idea row of a run, derived from its history: one per attempt node (a root draft included), oldest first,
    statuses current. A root draft is a whole-proof structure measured against the pinned reference proof, so its
    deltas say what the structure costs or gains over the original; with no reference it has no deltas."""
    published = committed_history(history, committed)
    graph = Graph.from_history(history, read_text, committed_operations=committed)
    nodes = {node.proof_id: node for node in graph.nodes}
    total = len((history[0].get("versions") if history else None) or [1])
    results: dict[str, dict] = {}
    moves: dict[str, str] = {}
    whens: dict[str, str] = {}
    idea_names: dict[str, str] = {}
    wholes: set[str] = set()
    profiles: dict[str, dict] = {}
    full_at: dict[str, float] = {}
    verified_at: dict[str, float] = {}
    edges: dict[str, dict] = {}
    for event in published:
        kind = event.get("kind")
        proof_id = event.get("proof_id")
        if kind in ("probe", "evaluation") and isinstance(event.get("result"), dict):
            results[proof_id] = event["result"]
        if kind in ("probe", "candidate"):
            # Runs before move/when carry the one free note, filed as the candidate's hypothesis.
            move = event.get("note") if kind == "probe" else event.get("hypothesis")
            if move and proof_id not in moves:
                moves[proof_id] = move
            if event.get("when") and proof_id not in whens:
                whens[proof_id] = event["when"]
            if event.get("idea") and proof_id not in idea_names:
                idea_names[proof_id] = event["idea"]
            if event.get("whole"):
                wholes.add(proof_id)
        elif kind == "profile" and isinstance(event.get("result"), dict):
            profiles[proof_id] = event["result"]
        elif kind == "edge":
            edges.setdefault(proof_id, event)
        elif kind == "evaluation" and event.get("mode") == "full" and isinstance(event.get("result"), dict):
            full_at.setdefault(proof_id, event["ts"])
            compat = event["result"].get("compat") or {}
            if len(compat) == total and all(item.get("passed") for item in compat.values()):
                verified_at.setdefault(proof_id, event["ts"])
    now = max((event.get("ts", 0.0) for event in published), default=0.0)

    # The run best as it stood over time: a verified node scoring above every earlier verified node.
    best_ts: dict[str, float] = {}
    top = None
    for proof_id in sorted(verified_at, key=verified_at.get):
        score = nodes[proof_id].score if proof_id in nodes else None
        if score is not None and (top is None or score > top + 1e-9):
            top = score
            best_ts[proof_id] = verified_at[proof_id]

    rows: list[dict] = []
    by_proof: dict[str, dict] = {}
    reference = next((node for node in graph.nodes if node.origin == "reference"), None)
    for proof_id, edge in edges.items():
        child = nodes.get(proof_id)
        root = edge.get("type") == "root"
        if child is None or (root and child.origin != "model"):
            continue
        named = reference or child if root else nodes.get((edge.get("from") or [None])[0])
        if named is None:
            continue
        # The filing parent is where the attempt was saved; the closest saved proof is what it actually changed.
        closest = None if root else nodes.get(edge.get("measured_parent"))
        parent, change = named, _changed(named, child)
        if closest is not None and closest is not named:
            other = _changed(closest, child)
            if len(other["old"]) + len(other["new"]) < len(change["old"]) + len(change["new"]):
                parent, change = closest, other
        attempt = child.attempts[0] if child.attempts else {}
        job = jobs.get(attempt.get("job_id")) or {}
        before, after = _heads(change["old"]), _heads(change["new"])
        removed, added = sorted(before - after), sorted(after - before)
        harness = edge.get("type") == "salvaged_from" or child.origin != "model"
        closed = child.status == "closed"
        old_text = "\n".join(s.text for s in change["old"])
        new_text = "\n".join(s.text for s in change["new"])
        fingerprint = hashlib.sha1(new_text.encode()).hexdigest()[:8]
        anchors = [anchor.lstrip("+") for anchor in change["anchors"]]
        signature = None if harness or root or not change["anchors"] or proof_id in wholes \
            else "+".join(change["anchors"]) + "|" + ",".join(removed) + "|" + ",".join(added)
        if signature is not None and not removed and not added:
            signature += "|" + fingerprint
        step_hb = _step_hb(parent, child, profiles, change) if closed else None
        d_hb = child.heartbeats - parent.heartbeats if closed and child.heartbeats and parent.heartbeats else None
        if parent is child:
            d_hb = step_hb = None
        shape, shape_text = shape_of(child.steps)
        row = {
            "shape": shape, "shape_text": shape_text, "goals": _goal_hashes(child.steps),
            "id": f"i{len(rows) + 1}", "ts": edge["ts"], "actor": attempt.get("actor_id"), "job": job.get("label"),
            "proof": proof_id, "idea_ref": idea_names.get(proof_id, ""),
            "whole": proof_id in wholes,
            "role": job.get("role", "sol"), "node": child.id, "parent": parent.id,
            "steps": [s.id for s in (change["new"] or change["old"])],
            "pstep": (change["old"] or change["new"] or [None])[0].id if (change["old"] or change["new"]) else None,
            "change": _snippet(old_text, new_text) if len(change["old"]) <= 1 and len(change["new"]) <= 1 else None,
            "removed": removed, "added": added, "anchors": anchors, "sig": signature, "fp": fingerprint,
            "d_tokens": child.tokens - parent.tokens if closed and child.tokens and parent.tokens and parent is not child
            else None,
            "d_hb": d_hb, "step_hb": step_hb, "tokens": child.tokens, "hb": child.heartbeats,
            "score": child.score, "verified": child.verified,
            "outcome": "closed" if closed else f"holes {len(child.holes)}" if child.status == "sketch"
            else _first_error(results.get(proof_id)) or "does not compile",
            "closed": closed, "move": moves.get(proof_id, ""), "when": whens.get(proof_id, ""),
            "harness": harness,
            "sources": (edge.get("operation") or {}).get("from") or edge.get("from") if harness else [],
            "kind": edge["type"], "call": attempt.get("tool_call_id") or "",
            "from": [] if root else [parent.proof_id, *(edge.get("from") or [])],
            "new_best": proof_id in best_ts, "best_ts": best_ts.get(proof_id),
            "settled": not closed or proof_id in full_at or now - edge["ts"] > 120,
            "win": _improves(child, parent, job.get("objective")) if closed and not harness and parent is not child else False,
        }
        rows.append(row)
        by_proof[proof_id] = row
    for row in rows:
        if row["harness"]:
            sources = " + ".join((by_proof.get(pid) or {}).get("id") or nodes[pid].id for pid in row["sources"])
            row["move"] = (_render("harness_salvage", source=sources) if row["kind"] == "salvaged_from"
                           else _render("harness_assembly", sources=sources) if len(row["sources"]) > 1
                           else _render("harness_other", source=sources))
    _statuses(rows, nodes, {proof_id: row["from"] for proof_id, row in by_proof.items()})
    _mark_structures(rows)
    return rows


def _mark_structures(rows: list[dict]) -> None:
    """A whole-proof draft (no step signature, and not a harness assembly) is a structure, labelled by its move."""
    for row in rows:
        if row["sig"] is None and not row["harness"]:
            row["kind"] = "structure"


def snapshot(history: list[dict], read_text, committed) -> tuple[list[dict], dict[str, dict]]:
    """(rows, jobs) of a run as its history stands: what `sync` writes and `lines_from` reads."""
    jobs = job_table(committed_history(history, committed))
    return build_rows(history, read_text, committed, jobs), jobs


def _statuses(rows: list[dict], nodes: dict, parents: dict[str, list[str]]) -> None:
    """Set kept, status and dead_trigger on every row from the current run best and the failures so far."""
    scored = [node for node in nodes.values() if node.verified and node.score is not None]
    lineage: set[str] = set()
    pending = [max(scored, key=lambda node: node.score).proof_id] if scored else []
    while pending:
        proof_id = pending.pop()
        if proof_id not in lineage:
            lineage.add(proof_id)
            pending += parents.get(proof_id, [])
    limit = text.numbers()["idea_dead_failures"]
    fails: dict[str, int] = {}
    wins: dict[str, int] = {}
    seen: dict[str, set[str]] = {}
    proof_of = {nodes_row.id: proof_id for proof_id, nodes_row in nodes.items()}
    for row in rows:
        row["kept"] = proof_of.get(row["node"]) in lineage
        row["dead_trigger"] = False
        sig = row["sig"]
        if sig is None:
            continue
        if row["win"] or row["kept"]:
            wins[sig] = wins.get(sig, 0) + 1
        elif row["win"] is False and row["settled"]:
            call = re.sub(r"-c\d+$", "", row.get("call") or "")
            calls = seen.setdefault(sig, set())
            if call and call in calls:
                continue
            if call:
                calls.add(call)
            fails[sig] = fails.get(sig, 0) + 1
            row["dead_trigger"] = fails[sig] == limit and not wins.get(sig)
    for row in rows:
        sig = row["sig"]
        dead = sig is not None and fails.get(sig, 0) >= limit and not wins.get(sig)
        row["status"] = ("kept" if row["kept"] else "win" if row["win"] else "pending" if not row["settled"]
                         else "dead" if dead and row["win"] is False else "failed")


# --- the file -----------------------------------------------------------------------------------------------------


@contextmanager
def _lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    fd = os.open(directory / LOCK, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _marker(history: list[dict]) -> list[int]:
    """What changes the rows: counts of the events they read."""
    kinds = ("edge", "probe", "candidate", "evaluation", "profile")
    counts = [sum(1 for event in history if event.get("kind") == kind) for kind in kinds]
    return [*counts, sum(1 for event in history if event.get("type") in ("delegation", "job_message")), 2]


def sync(directory: Path) -> list[dict]:
    """The run's idea rows, rebuilt and written to `ideas.jsonl` when the run changed since the file was written."""
    with _lock(directory):
        history = campaign.events(directory)
        marker = _marker(history)
        path = directory / FILE
        try:
            lines = path.read_text().splitlines()
            meta = json.loads(lines[0]) if lines else {}
        except (OSError, ValueError):
            lines, meta = [], {}
        if meta.get("marker") == marker:
            return [json.loads(line) for line in lines[1:]]
        rows = snapshot(history, campaign._proof_reader(directory), committed_operation_ids(directory))[0]
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text("\n".join([json.dumps({"marker": marker}), *(json.dumps(row, ensure_ascii=False) for row in rows)]) + "\n")
        os.replace(temporary, path)
        return rows


# --- lines --------------------------------------------------------------------------------------------------------


def _effect(row: dict) -> str:
    """Tokens and heartbeats gained: the changed steps' heartbeats when profiled, else the whole proof's, flagged."""
    parts = []
    if row["d_tokens"] is not None:
        parts.append(_render("effect_tok", value=_signed(row["d_tokens"])))
    if row["step_hb"] is not None:
        parts.append(_render("effect_hb", value=_signed(row["step_hb"])))
    elif row["d_hb"] is not None:
        parts.append(_render("effect_hb_proof", value=_signed(row["d_hb"])))
    return ", ".join(parts)


def _gain(row: dict, objective: str | None = None) -> float:
    """What the row saved, in tokens, on one axis or on both at the report's exchange."""
    tokens = -(row["d_tokens"] or 0)
    heartbeats = -(row["step_hb"] if row["step_hb"] is not None else row["d_hb"] or 0)
    return tokens if objective == "tokens" else heartbeats if objective == "heartbeats" \
        else tokens + heartbeats / HB_PER_TOKEN


def _significant(row: dict) -> bool:
    numbers = text.numbers()
    heartbeats = row["step_hb"] if row["step_hb"] is not None else row["d_hb"]
    return ((row["d_tokens"] or 0) <= -numbers["idea_win_tokens"]
            or (heartbeats or 0) <= -numbers["idea_win_heartbeats"])


def _change(row: dict) -> str:
    if row["change"]:
        return _render("change", old=row["change"]["old"], new=row["change"]["new"])
    return ""


def _line(head: str, *parts: str) -> str:
    return SEP.join([head, *(part for part in parts if part)])


def best_line(row: dict) -> str:
    where = _render("where", step=row["pstep"], node=row["parent"]) if row["pstep"] else ""
    return _line(_render("best_head", node=row["node"], score=round(row["score"], 2) if row["score"] is not None else "-",
                         parent=row["parent"]), ": ".join(part for part in (where, _change(row)) if part),
                 _effect(row), row["move"])


def _bare(note: str) -> str:
    """A note without node ids (older runs wrote them): technique lines are for actors that cannot see those nodes."""
    return " ".join(_NODE_REF.sub("", note).split())


def technique_line(row: dict) -> str:
    when = _bare(row["when"])
    return _line(_render("technique_head"), _bare(row["move"]), _render("when", when=when) if when else "",
                 _change(row), _effect(row))


def dead_line(rows: list[dict], sig: str) -> str:
    group = [row for row in rows if row["sig"] == sig and row["status"] in ("failed", "dead")]
    first = group[0]
    error = next((row["outcome"] for row in group if row["outcome"] != "closed" and not row["outcome"].startswith("holes")), "")
    # A change too long to show as a snippet is named by the tactic words it swaps, else by what its first try said.
    tactics = _render("change_tactics", old=", ".join(first["removed"]) or "∅", new=", ".join(first["added"]) or "∅") \
        if first["removed"] or first["added"] else _bare(first["move"])
    return _line(_render("dead_head", where=_render("where", step=first["pstep"], node=first["parent"])),
                 _change(first) or tactics, _render("fails", count=len(group)), _render("error", error=error) if error else "")


# --- the board ----------------------------------------------------------------------------------------------------

_ID = re.compile(r"I[1-9][0-9]*")
_KINDS = {"tokens": "structure", "heartbeats": "structure", "family": "structure", "proof": "structure",
          "trim": "tighten", "merge": "merge", "step": "step"}
_DONE = frozenset(("handled", "completed", "failed", "exhausted", "cancelled"))  # the job states orchestration ends a job in
_NEW = re.compile(r"new\s*:\s*", re.I)


def _clean(value) -> str:
    return " ".join(str(value or "").split())


def _measure(role: str) -> str:
    return role if role in ("tokens", "heartbeats") else "score"


def _value(row: dict, measure: str) -> float | None:
    """The row's standing on a measure, higher is better (tokens and heartbeats count down); None unless it is a
    verified closed proof."""
    if not row["closed"] or not row["verified"]:
        return None
    value = {"tokens": row["tokens"], "heartbeats": row["hb"], "score": row["score"]}[measure]
    return None if value is None else -value if measure != "score" else value


def _call_key(call: str, fallback: str) -> str:
    """One compile call is one attempt: code-mode inner calls share their outer call's id up to a `-c<N>` suffix."""
    return re.sub(r"-c\d+$", "", call) if call else fallback


def derive(published: list[dict], rows: list[dict], jobs: dict[str, dict]) -> dict:
    """The idea board of a run, derived from its history alone: {ideas (in id order), by_id, run (the best verified
    row), trunk (the id of the structure idea that started the run best's lineage, or None), operations (operation id
    to idea id for each delegation and message), unlabelled, ended (labels of ended jobs)}. Sets `idea` on every row.

    Every model attempt call (compile calls with their rows, scratch calls, rejected calls) attaches to exactly one
    idea: the call's own `idea`, else the idea the job holds now, else Sol's previous one; Sol's first unlabelled call
    opens an unlabelled idea. A delegation opens an idea (the task is its label) and a message naming one opens or
    switches it. Harness rows (salvage, assembly) take the idea of their first source."""
    ideas: dict[str, dict] = {}
    labels: dict[tuple[str, str], str] = {}
    current: dict[str, str] = {}
    operations: dict[str, str] = {}
    calls: dict[str, dict] = {}
    stream: list[tuple] = []
    cancelled: set[str] = set()

    def label_of(job_id) -> str | None:
        return jobs[job_id]["label"] if job_id in jobs else None

    def note(key: str, ts: float, actor, job, raw: str, whole: bool, found: list[dict], order: int) -> None:
        call = calls.setdefault(key, {"key": key, "ts": ts, "actor": actor, "job": job, "raw": "", "whole": False,
                                      "rows": [], "order": order})
        call["ts"] = min(call["ts"], ts)
        call["raw"] = call["raw"] or raw
        call["whole"] = call["whole"] or whole
        call["rows"] += found
        call["job"] = call["job"] or job

    for order, event in enumerate(published):
        kind, typ = event.get("kind"), event.get("type")
        if typ == "delegation" and event.get("job_id") in jobs:
            stream.append((event["ts"], 0, order, "delegation", event))
        elif typ == "job_message" and event.get("job_id") in jobs and event.get("disposition") == "sent":
            stream.append((event["ts"], 0, order, "message", event))
        elif typ == "assignment_state" and event.get("state") == "cancelled" and event.get("job_id") in jobs:
            cancelled.add(label_of(event["job_id"]))
        elif kind == "scratch" and event.get("phase") == "accepted":
            note(_call_key(event.get("tool_call_id") or "", f"scratch:{order}"), event["ts"], event.get("actor_id"),
                 label_of(event.get("job_id")), _clean(event.get("idea")), False, [], order)
        elif kind == "rejected" and event.get("tool") in ("compile", "scratch"):
            arguments = event.get("arguments") if isinstance(event.get("arguments"), dict) else {}
            note(f"rejected:{order}", event.get("ts", 0.0), event.get("actor"), label_of(event.get("job")),
                 _clean(arguments.get("idea")), "drafts" in arguments, [], order)
    for number, row in enumerate(rows):
        row["idea"] = None
        if not row["harness"]:
            note(_call_key(row.get("call") or "", f"row:{row['id']}"), row["ts"], row["actor"], row["job"],
                 row.get("idea_ref") or "", row["sig"] is None or row["whole"], [row], len(published) + number)
    stream += [(call["ts"], 1, call["order"], "call", call) for call in calls.values()]

    def new(kind: str, label: str, owner: str, measure: str, ts: float, unlabelled: bool = False,
            given: bool = True) -> str:
        idea = {"id": f"I{len(ideas) + 1}", "kind": kind, "label": label, "owner": owner, "measure": measure, "ts": ts,
                "calls": [], "unlabelled": unlabelled, "given": given}
        ideas[idea["id"]] = idea
        labels.setdefault((owner, label.casefold()), idea["id"])
        return idea["id"]

    def named(raw: str, owner: str, kind: str, measure: str, ts: float, fallback: str = "") -> str:
        """An existing id, else the idea with that label for this owner (opened when new). Never rejects."""
        if _ID.fullmatch(raw) and raw in ideas:
            return raw
        label = _clean(fallback) if raw.casefold() == "new" else _NEW.sub("", raw)
        label = label or raw
        return labels.get((owner, label.casefold())) or new(kind, label, owner, measure, ts,
                                                            given=raw.casefold() != "new")

    sol_last: list[str] = []
    for ts, _rank, _order, kind, item in sorted(stream, key=lambda entry: entry[:3]):
        if kind in ("delegation", "message"):
            job = jobs[item["job_id"]]
            owner = job["label"]
            if owner not in current:
                current[owner] = new(_KINDS.get(job["role"], "step"), _clean(item.get("task") or item.get("text")), owner,
                                     _measure(job["role"]), ts, given=False)
            elif item.get("idea"):
                held = ideas[current[owner]]
                current[owner] = named(_clean(item["idea"]), owner, held["kind"], held["measure"], ts,
                                       item.get("task") or item.get("text") or "")
            if item.get("operation_id"):
                operations[item["operation_id"]] = current[owner]
            continue
        owner = item["job"] if item["job"] in current else None
        if owner is not None:
            held = ideas[current[owner]]
            chosen = named(item["raw"], owner, held["kind"], held["measure"], ts) if item["raw"] else current[owner]
        else:
            shape = "structure" if item["whole"] else "step"
            if item["raw"]:
                chosen = named(item["raw"], "sol", shape, "score", ts)
            elif sol_last:
                chosen = sol_last[0]
            else:
                chosen = new(shape, _render("unlabelled"), "sol", "score", ts, unlabelled=True, given=False)
            sol_last[:] = [chosen]
        item["idea"] = chosen
        ideas[chosen]["calls"].append(item)
        for row in item["rows"]:
            row["idea"] = chosen
    by_proof = {row["proof"]: row for row in rows if row.get("proof")}
    for row in rows:
        if row["harness"]:
            source = next((by_proof[proof] for proof in row["sources"] if proof in by_proof), None)
            row["idea"] = source["idea"] if source else None

    ended = {job["label"] for job in jobs.values() if job.get("state") in _DONE}
    verified = [row for row in rows if row["closed"] and row["verified"] and row["score"] is not None]
    run = max(verified, key=lambda row: row["score"], default=None)
    lineage = [row for row in rows if row["kept"] and not row["harness"] and row["idea"]
               and ideas[row["idea"]]["kind"] == "structure"]
    trunk = min(lineage, key=lambda row: row["ts"])["idea"] if lineage else None
    numbers = text.numbers()
    for idea in ideas.values():
        _standing(idea, [row for row in rows if row["idea"] == idea["id"] and not row["harness"]], run,
                  idea["owner"] in cancelled, numbers)
    return {"ideas": list(ideas.values()), "by_id": ideas, "run": run, "trunk": trunk, "operations": operations,
            "unlabelled": any(idea["unlabelled"] for idea in ideas.values()), "ended": ended, "rows": rows,
            "lines": _structure_lines(rows, ideas)}


def _compiled(row: dict) -> bool:
    return row["closed"] or row["outcome"].startswith("holes")


def _structure_lines(rows: list[dict], ideas: dict[str, dict]) -> dict[str, dict]:
    """The structures of the run by signature (see shape_of), oldest first: {shape: {shape, text, gloss, idea, rows,
    compiled, best_row}}. A structure exists once a whole-proof attempt carries its signature; every model attempt with
    that signature belongs to it, whatever label or idea it was filed under. `gloss` is the first label a model gave
    one of its attempts (a delegation's task is not a name), else None, and only a gloss; `compiled` are the attempts that compiled; `best_row` is its best verified closed node by score."""
    groups: dict[str, list[dict]] = {}
    for row in rows:
        if not row["harness"]:
            groups.setdefault(row["shape"], []).append(row)
    found = {}
    for shape, group in groups.items():
        first = next((row for row in group if row["idea"] and ideas[row["idea"]]["kind"] == "structure"), None)
        if first is None:
            continue
        verified = [row for row in group if row["closed"] and row["verified"] and row["score"] is not None]
        named = next((ideas[row["idea"]]["label"] for row in group if row["idea"] and ideas[row["idea"]]["given"]), None)
        found[shape] = {"shape": shape, "text": first["shape_text"], "gloss": named,
                        "idea": first["idea"], "rows": group, "compiled": [row for row in group if _compiled(row)],
                        "best_row": max(verified, key=lambda row: row["score"], default=None)}
    return found


def _streak(calls: list[dict], measure: str) -> tuple[int, int]:
    """(attempt calls since the last gain on a measure, gains after the first closed proof), settled calls only."""
    running, stale, improved = None, 0, 0
    for call in sorted(calls, key=lambda call: call["ts"]):
        if not call["rows"] or any(not row["settled"] for row in call["rows"]):
            continue
        value = max((v for v in (_value(row, measure) for row in call["rows"]) if v is not None), default=None)
        if value is not None and (running is None or value > running + 1e-9):
            improved += running is not None
            running, stale = value, 0
        else:
            stale += 1
    return stale, improved


def _standing(idea: dict, mine: list[dict], run: dict | None, parked: bool, numbers: dict) -> None:
    """Set best_row, best, attempts, stale and status on one idea from its rows and calls."""
    measure = idea["measure"]
    scored = [(_value(row, measure), row) for row in mine if _value(row, measure) is not None]
    best = max(scored, key=lambda pair: pair[0], default=(None, None))[1]
    stale = _streak(idea["calls"], measure)[0]
    near = run is not None and best is not None and (
        run["score"] - best["score"] <= numbers["idea_promising_points"] if measure == "score"
        else (_value(best, measure) or 0) > (_value(run, measure) if _value(run, measure) is not None else float("-inf")))
    idea.update(
        rows=mine, best_row=best, attempts=len(idea["calls"]), stale=stale,
        best=None if best is None else best["tokens"] if measure == "tokens" else best["hb"] if measure == "heartbeats"
        else round(best["score"], 2))
    idea["status"] = ("in_best" if any(row["kept"] for row in mine) else "parked" if parked
                      else "refuted" if idea["kind"] != "tighten"
                      and stale >= numbers["idea_refuted_structure_attempts" if idea["kind"] == "structure"
                                           else "idea_refuted_attempts"]
                      else "promising" if near else "trying" if idea["calls"] else "proposed")


def idea_for_operation(board: dict, operation_id: str | None) -> str | None:
    """The idea id the delegation or message made by this operation holds, or None."""
    return board["operations"].get(operation_id) if operation_id else None


def _open(board: dict, idea: dict) -> bool:
    return idea["status"] not in ("refuted", "parked") and idea["owner"] not in board["ended"]


def _merged(rows: list[dict], first: set[str], second: set[str]) -> bool:
    """True when some saved node was built from nodes of both proof sets."""
    return any(set(row["from"]) & first and set(row["from"]) & second for row in rows)


def _goal_steps(row: dict, costs, cache: dict) -> dict[str, dict]:
    """Goal hash to the cheapest step of a node that closes that goal: {step, tokens, heartbeats}. The cost rows come
    from `costs` (campaign.step_costs); a node with no recorded goals has none."""
    if not row["goals"]:
        return {}
    if row["proof"] not in cache:
        cache[row["proof"]] = {entry["step"]: entry for entry in costs(row["proof"])}
    found: dict[str, dict] = {}
    for step, goal in row["goals"].items():
        entry = cache[row["proof"]].get(step)
        if entry is not None and (goal not in found or _price(entry) < _price(found[goal])):
            found[goal] = entry
    return found


def _price(entry: dict) -> float:
    return (entry["tokens"] or 0) + (entry["heartbeats"] or 0) / HB_PER_TOKEN


def _saves(here: dict, there: dict) -> tuple[int, int] | None:
    """(tokens, heartbeats) saved by closing a goal as `there` does instead of as `here` does, when the saving is
    significant (`idea_win_tokens` or `idea_win_heartbeats`) and positive overall; else None. An unmeasured axis is 0."""
    tokens = (here["tokens"] or 0) - (there["tokens"] or 0) if here["tokens"] is not None and there["tokens"] is not None else 0
    beats = (here["heartbeats"] or 0) - (there["heartbeats"] or 0) \
        if here["heartbeats"] is not None and there["heartbeats"] is not None else 0
    numbers = text.numbers()
    if (tokens >= numbers["idea_win_tokens"] or beats >= numbers["idea_win_heartbeats"]) and tokens + beats / HB_PER_TOKEN > 0:
        return tokens, beats
    return None


def compare_goals(base: dict, other: dict, costs, cache: dict) -> tuple[list[dict], list[dict]]:
    """Per goal that both nodes close (matched by the goal state before the step, never by step number): (takes, gives).
    `takes` are the goals the other node closes significantly cheaper than the base, `gives` those the base closes
    significantly cheaper. Each is {goal, step, other_step, tokens, heartbeats} with the saving."""
    mine, theirs = _goal_steps(base, costs, cache), _goal_steps(other, costs, cache)
    takes, gives = [], []
    for goal in mine.keys() & theirs.keys():
        for found, here, there in ((takes, mine[goal], theirs[goal]), (gives, theirs[goal], mine[goal])):
            saved = _saves(here, there)
            if saved:
                found.append({"goal": goal, "step": mine[goal]["step"], "other_step": theirs[goal]["step"],
                              "tokens": saved[0], "heartbeats": saved[1]})
    order = {goal: number for number, goal in enumerate(base["goals"].values())}
    for found in (takes, gives):
        found.sort(key=lambda item: order[item["goal"]])
    return takes, gives


def _difference(first: str, second: str) -> float:
    """How different two structure signatures are, 0 (same) to 1, over their step heads."""
    return 1 - difflib.SequenceMatcher(None, first.split(">"), second.split(">"), autojunk=False).ratio()


def board_gaps(board: dict, rows: list[dict], costs=None) -> list[dict]:
    """The gaps in the portfolio now, as {kind, ideas[, proofs]}: `structure` when the run has a best and no structure
    idea besides the trunk is open (`ideas` are the structures with a compiled attempt); `merge` when the run best and
    the best node of another structure are complementary: each closes some goal significantly cheaper than the other
    (see compare_goals), and no saved node builds on both. Of the complementary structures the most different from the
    run best, by signature, is named; `proofs` are the run best's and that structure's best node. A merge gap needs
    `costs`."""
    found = []
    structures = [idea for idea in board["ideas"] if idea["kind"] == "structure"]
    if board["run"] is not None and not any(_open(board, idea) and idea["id"] != board["trunk"] for idea in structures):
        found.append({"kind": "structure",
                      "ideas": [line["idea"] for line in board["lines"].values() if line["compiled"]]})
    base = board["run"]
    if base is None or costs is None or not base["goals"]:
        return found
    cache: dict = {}
    base_line = board["lines"].get(base["shape"])
    base_idea = base["idea"] or (base_line or {}).get("idea")
    base_proofs = {row["proof"] for row in (base_line["rows"] if base_line else [base])}
    options = []
    for line in board["lines"].values():
        other = line["best_row"]
        if other is None or line["shape"] == base["shape"] or base_idea is None \
                or _merged(rows, base_proofs, {row["proof"] for row in line["rows"]}):
            continue
        takes, gives = compare_goals(base, other, costs, cache)
        if takes and gives:
            options.append((_difference(base["shape_text"], line["text"]), line))
    if options:
        line = max(options, key=lambda pair: pair[0])[1]
        found.append({"kind": "merge", "ideas": [base_idea, line["idea"]], "proofs": [base["proof"], line["best_row"]["proof"]]})
    return found


def sol_requests(directory: Path) -> int:
    """How many model requests Sol has made: the distinct requests behind its usage_evidence rows in the run's
    cost-ledger.jsonl (one row per model response, written when the response ends)."""
    try:
        lines = (directory / "cost-ledger.jsonl").read_text().splitlines()
    except FileNotFoundError:
        return 0
    found = {row.get("request_id") for row in (json.loads(line) for line in lines if line.strip())
             if row.get("kind") == "usage_evidence" and row.get("actor_id") == "sol"}
    return len(found - {None})


# --- views --------------------------------------------------------------------------------------------------------


def _ref(idea: dict) -> str:
    return _render("idea_ref", id=idea["id"], label=idea["label"])


def _owner(idea: dict) -> str:
    return _render("role_sol") if idea["owner"] == "sol" else idea["owner"]


def _island_best(idea: dict) -> str:
    """The island's best on its own objective, always with the unit."""
    row, measure = idea["best_row"], idea["measure"]
    if row is None:
        return "-"
    value = row["tokens"] if measure == "tokens" else row["hb"] if measure == "heartbeats" else round(row["score"], 2)
    return _render(f"portfolio_best_{measure}", value=value)


def _standing_text(row: dict | None, measure: str) -> str:
    if row is None:
        return _render("island_none")
    value = row["tokens"] if measure == "tokens" else row["hb"] if measure == "heartbeats" else round(row["score"], 2)
    return _render(f"island_best_{measure}", node=row["node"], value=value)


def _item(priority: int, order: float, key: str, fingerprint, line: str, gap: str | None = None) -> tuple:
    return priority, order, key, fingerprint, line, gap


def _sol_items(board: dict, rows: list[dict], state: dict, best_of, costs) -> list[tuple]:
    """Sol's view: the portfolio of structure ideas, the gaps, the costliest steps nobody tried, refuted ideas."""
    items = []
    for number, gap in enumerate(board_gaps(board, rows, costs)):
        refs = ", ".join(_ref(board["by_id"][name]) for name in gap["ideas"])
        key = f"gap_{gap['kind']}"
        if gap["kind"] == "structure":
            key += "" if board["trunk"] else "_open" if refs else "_none"
        items.append(_item(0, number, f"g:{gap['kind']}", gap["ideas"] if gap["kind"] == "merge" else True,
                           _render(key, ideas=refs) if refs else _render(key), gap["kind"]))
    if board["unlabelled"]:
        items.append(_item(1, 0, "g:label", True, _render("label_compiles")))
    now = time.time()
    wait = text.numbers()["idea_silent_minutes"] * 60
    for idea in board["ideas"]:
        number = int(idea["id"][1:])
        if idea["owner"] != "sol" and not idea["calls"] and _open(board, idea) and now - idea["ts"] >= wait:
            items.append(_item(1, number, f"s:{idea['id']}", True,
                               _render("idea_silent", id=idea["id"], owner=_owner(idea), minutes=int((now - idea["ts"]) // 60))))
        if idea["kind"] == "structure":
            items.append(_item(2, number, f"p:{idea['id']}", [_island_best(idea), idea["status"]],
                               _render("portfolio", idea=_ref(idea), best=_island_best(idea),
                                       status=_render(f"idea_status_{idea['status']}"))))
        if idea["status"] == "refuted":
            items.append(_item(3, number, f"r:{idea['id']}", True, _render("refuted", idea=_ref(idea), count=idea["stale"])))
    return items + _untried_items(rows, board, state, best_of, costs)


def _untried_items(rows: list[dict], board: dict, state: dict, best_of, costs) -> list[tuple]:
    """The costliest steps of the run best that nobody tried, named once. The board costs a graph build, so it is
    rebuilt only when the rows changed."""
    stamp = [len(rows), sum(1 for row in rows if row["verified"])]
    if best_of is None or costs is None:
        return []
    if state.get("board_at") != stamp:
        state["board_at"] = stamp
        state["untried"] = None
        node = best_of()
        if node is not None:
            numbers = text.numbers()
            entries = board_entries(rows, board, node, costs(node.proof_id))
            names = [entry for entry in entries[: numbers["board_digest_rank"]] if not entry["tries"]][: numbers["board_digest_steps"]]
            if names:
                steps = ", ".join(_render("board_untried_step", step=entry["step"],
                                          cost=_render("effect_hb", value=entry["heartbeats"]) if entry["heartbeats"] is not None
                                          else _render("effect_tok", value=_shown(entry["tokens"]))) for entry in names)
                state["untried"] = [names[0]["hash"], _render("board_untried_line", node=node.id, steps=steps)]
    found = state.get("untried")
    return [_item(4, 0, f"u:{found[0]}", True, found[1])] if found else []


def _trim_items(board: dict, rows: list[dict], job: str | None, since: float) -> list[tuple]:
    """Trim's view: the newest best other actors made, what they gained on steps and what died there."""
    items = []
    bests = [row for row in rows if row["new_best"] and row["job"] != job and row["best_ts"] > since]
    if bests:
        newest = max(bests, key=lambda row: row["best_ts"])
        items.append(_item(0, 0, f"b:{newest['id']}", True, best_line(newest)))
    for row in rows:
        if row["harness"] or not row["settled"] or row["sig"] is None or row["job"] == job:
            continue
        sig = row["sig"]
        kind = (board["by_id"].get(row["idea"]) or {}).get("kind")
        number = int(row["id"][1:])
        if row["dead_trigger"] and kind in ("step", "tighten"):
            items.append(_item(1, number, f"d:{sig}", True, dead_line(rows, sig)))
        elif row["status"] in ("win", "kept") and row["closed"] and _significant(row) \
                and (_bare(row["move"]) or row["change"]) \
                and not any(other["sig"] == sig and other["status"] == "dead" for other in rows):
            items.append(_item(2, -_gain(row), f"t:{sig}", True, technique_line(row)))
    return items


def _line_name(board: dict, row: dict) -> str:
    """A node with the gloss of the structure it belongs to (by signature) when that structure has one, else its id."""
    line = board["lines"].get(row["shape"])
    return _render("named_node", label=line["gloss"], node=row["node"]) if line and line["gloss"] else row["node"]


def _merge_items(board: dict, costs) -> list[tuple]:
    """Merge's view, per goal: for each step of the run best, the cheapest closing of the same goal (matched by the
    goal before the step) among the best nodes of the structures, only where one is significantly cheaper than the
    run best; then one line naming the base and the steps to take."""
    base = board["run"]
    if base is None or costs is None or not base["goals"]:
        return []
    cache: dict = {}
    best: dict[str, dict] = {}
    for line in board["lines"].values():
        other = line["best_row"]
        if other is None or line["shape"] == base["shape"]:
            continue
        for take in compare_goals(base, other, costs, cache)[0]:
            if take["goal"] not in best or _price_saved(take) > _price_saved(best[take["goal"]]["take"]):
                best[take["goal"]] = {"take": take, "row": other}
    ordered = sorted(best.values(), key=lambda item: int(item["take"]["step"][1:]))
    if not ordered:
        return []
    items = []
    parts = []
    for number, item in enumerate(ordered):
        take, row = item["take"], item["row"]
        saving = _render("saves", tokens=take["tokens"], heartbeats=take["heartbeats"])
        parts.append(_render("merge_take_part", step=take["step"], line=_line_name(board, row), saving=saving))
        if number < text.numbers()["board_merge_goals"]:
            items.append(_item(1, number, f"m:{take['goal']}", [row["node"], take["other_step"], take["tokens"], take["heartbeats"]],
                               _render("merge_goal", step=take["step"], base=base["node"], other=take["other_step"],
                                       line=_line_name(board, row), saving=saving)))
    items.append(_item(0, 0, "m:take", parts, _render("merge_take", line=_line_name(board, base),
                                                      takes="; ".join(parts))))
    return items


def _price_saved(take: dict) -> float:
    return take["tokens"] + take["heartbeats"] / HB_PER_TOKEN


def _leader(board: dict, measure: str) -> dict | None:
    """The run's best verified closed node on a measure, any author."""
    scored = [row for row in board["rows"] if _value(row, measure) is not None]
    return max(scored, key=lambda row: _value(row, measure), default=None)


def _island_items(board: dict, role: str, job: str | None) -> list[tuple]:
    """An island's view, the same for every island on its own measure (tokens, heartbeats, score for a family): its best
    node against the run's best on that measure, re-sent whenever either side changes; after `island_exhausted_attempts`
    attempt calls in a row without a gain, the line now winning on that measure; and the structures other actors
    compiled, each once."""
    own = [idea for idea in board["ideas"] if idea["owner"] == job]
    measure = _measure(role)
    items = []
    if any(idea["calls"] for idea in own):
        mine = max((row for idea in own for row in idea["rows"] if _value(row, measure) is not None),
                   key=lambda row: _value(row, measure), default=None)
        lead = _leader(board, measure)
        items.append(_item(0, 0, "o", [(row["node"], _value(row, measure)) if row else None for row in (mine, lead)],
                           _render("own_vs_run", own=_standing_text(mine, measure), run=_standing_text(lead, measure))))
        stale = _streak([call for idea in own for call in idea["calls"]], measure)[0]
        limit = text.numbers()["island_exhausted_attempts"]
        if stale >= limit and lead is not None:
            winning = _standing_text(lead, measure)
            gloss = (board["lines"].get(lead["shape"]) or {}).get("gloss")
            items.append(_item(0, 1, "x", [lead["node"], stale // limit],
                               _render("exhausted", count=stale,
                                       line=_render("line_of", label=gloss, standing=winning) if gloss else winning)))
    seen = [line for line in board["lines"].values() if any(row["job"] != job for row in line["compiled"])]
    covered = [_line_name(board, line["best_row"] or line["compiled"][0]) for line in seen]
    if covered:
        items.append(_item(1, 0, "c", [line["shape"] for line in seen], _render("covered", ideas=", ".join(covered))))
    return items


def _items(board: dict, rows: list[dict], jobs: dict[str, dict], role: str, job: str | None, state: dict, best_of, costs,
           since: float) -> list[tuple]:
    if role == "sol":
        return _sol_items(board, rows, state, best_of, costs)
    if role == "trim":
        return _trim_items(board, rows, job, since)
    if role == "merge":
        return _merge_items(board, costs)
    if role in ("tokens", "heartbeats", "family"):
        return _island_items(board, role, job)
    return []


def _deliver(items: list[tuple], state: dict) -> list[str]:
    """The items whose fingerprint differs from the one last sent, at most `idea_push_lines` lines, the overflow one
    "+N more" line. Only the lines shown are marked sent; the rest come back on a later turn."""
    sent = state.setdefault("sent", {})
    fresh = sorted((item for item in items if sent.get(item[2]) != item[3]), key=lambda item: (item[0], item[1]))
    cap = text.numbers()["idea_push_lines"]
    shown = fresh if len(fresh) <= cap else fresh[: cap - 1]
    withheld = fresh[len(shown):]
    for item in shown:
        sent[item[2]] = item[3]
    state["last"] = {"shown": [item[2] for item in shown], "more": [item[2] for item in withheld]}
    return [item[4] for item in shown] + ([_render("more", count=len(withheld))] if withheld else [])


def _track_gaps(items: list[tuple], state: dict, requests: int) -> None:
    """Record, for each gap now open, when it appeared and the Sol request count at which its line was first shown;
    a gap that closed is forgotten (it is told again if it returns)."""
    gaps = state.setdefault("gaps", {})
    open_now = {item[5]: item for item in items if item[5]}
    for kind in [kind for kind in gaps if kind not in open_now]:
        del gaps[kind]
        state.get("sent", {}).pop(f"g:{kind}", None)
    shown = set(state["last"]["shown"])
    for kind, item in open_now.items():
        entry = gaps.setdefault(kind, {"since_ts": time.time(), "shown": None})
        if entry["shown"] is None and item[2] in shown:
            entry["shown"] = requests
            entry["shown_ts"] = time.time()


def lines_from(board: dict, rows: list[dict], jobs: dict[str, dict], actor: str, bucket: dict, costs=None, best=None,
               requests: int = 0) -> tuple[str, list[str]]:
    """(role, lines): an actor's board lines for this turn (see the views above), its delivery state kept in `bucket`."""
    state = bucket.setdefault("ideas", {})
    job = next((item for item in jobs.values() if item["actor"] == actor), None)
    if job is None and actor != "sol":
        return "sol", []
    role = job["role"] if job and actor != "sol" else "sol"
    if "since" not in state:  # a new actor's packet already names the run best
        state["since"] = max((row["best_ts"] for row in rows if row["new_best"]), default=0.0)
    items = _items(board, rows, jobs, role, job["label"] if job else None, state, best, costs, state["since"])
    lines = _deliver(items, state)
    if role == "sol":
        _track_gaps(items, state, requests)
    return role, lines


def _snapshot(directory: Path) -> tuple[list[dict], dict[str, dict], dict]:
    rows = sync(directory)
    published = published_history(directory, campaign.events(directory))
    jobs = job_table(published)
    return rows, jobs, derive(published, rows, jobs)


def lines_for(directory: Path, actor: str, bucket: dict) -> tuple[str, list[str]]:
    """lines_from for the run as it stands in `directory`; nothing when the run cannot be read."""
    try:
        rows, jobs, board = _snapshot(directory)
        from arena import orchestration

        return lines_from(board, rows, jobs, actor, bucket, lambda proof_id: campaign.step_costs(directory, proof_id),
                          lambda: orchestration.run_best(directory), sol_requests(directory) if actor == "sol" else 0)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        # The board never breaks a tool call, but the failure is on record.
        with suppress(OSError):
            campaign._append(directory, {"kind": "lines_error", "actor": actor,
                                         "error_type": type(error).__name__, "message": str(error)[:300]})
        return "sol", []


def gaps(directory: Path) -> list[dict]:
    """The portfolio gaps open now, for the harness to act on: [{kind: structure|merge, ideas, labels, proofs, since_ts,
    shown_at_sol_request, shown_ts, acted}]. `ideas` are the ids the gap names with their `labels`; `proofs` are the best
    proof ids of a merge gap (the run best and the other structure's best, as of this call). `since_ts` is when Sol's board first saw the gap, `shown_at_sol_request` the
    number of Sol model requests made (see sol_requests) when its line was first shown to Sol and `shown_ts` the time
    (both None while not shown); `acted` is true once the harness started a job for this occurrence."""
    rows, _jobs, board = _snapshot(directory)
    from arena import reply

    try:
        kept = json.loads((directory / reply.DELIVERY_FILE).read_text())["actors"]["sol"]["ideas"]["gaps"]
    except (OSError, ValueError, KeyError, TypeError):
        kept = {}
    found = []
    costs = lambda proof_id: campaign.step_costs(directory, proof_id)  # noqa: E731
    for gap in board_gaps(board, rows, costs):
        entry = kept.get(gap["kind"]) or {}
        found.append({
            "kind": gap["kind"], "ideas": gap["ideas"], "labels": [board["by_id"][name]["label"] for name in gap["ideas"]],
            "proofs": gap.get("proofs", []),
            "since_ts": entry.get("since_ts", time.time()), "shown_at_sol_request": entry.get("shown"),
            "shown_ts": entry.get("shown_ts"), "acted": bool(entry.get("acted"))})
    return found


# --- steps of the best --------------------------------------------------------------------------------------------


def _best_text(row: dict | None) -> str:
    """A best row's gain and where it was made (a whole-proof heartbeat figure names no step)."""
    if row is None:
        return _render("no_gain")
    if row["step_hb"] is None and row["d_hb"] is not None:
        return _render("best_proof", effect=_effect(row))
    return _render("best_on", effect=_effect(row), step=row["pstep"])


def _shown(value) -> str:
    return "-" if value is None else str(value)


def board_entries(rows: list[dict], board: dict, node, priced: list[dict]) -> list[dict]:
    """The run best's costliest steps (`priced` is campaign.step_costs of it), each with its attempts so far (every
    attempt on that step text, in any node), the best gain, the open ideas that tried it and its dead ends. `tries`
    0 is untried."""
    hashes = {step.id: step.hash for step in node.steps}
    entries = []
    for cost in priced[: text.numbers()["board_steps"]]:
        tried = [row for row in rows if not row["harness"] and hashes.get(cost["step"]) in row["anchors"]]
        gains = [row for row in tried if row["closed"] and _gain(row) > 0]
        open_ids = {row["idea"] for row in tried if row["idea"] and _open(board, board["by_id"][row["idea"]])}
        entries.append({**cost, "hash": hashes.get(cost["step"]), "tries": len(tried),
                        "best": max(gains, key=_gain, default=None),
                        "open": sorted(open_ids, key=lambda name: int(name[1:])),
                        "dead": len({row["sig"] for row in tried if row["status"] == "dead"})})
    return entries


def board_lines(entries: list[dict], node) -> list[str]:
    lines = [_render("board_head", node=node.id)]
    for entry in entries:
        if entry["tries"]:
            state = _render("board_tried", count=entry["tries"], best=_best_text(entry["best"]))
            state += (_render("board_open", ids=" ".join(entry["open"])) if entry["open"] else "") \
                + (_render("board_dead", count=entry["dead"]) if entry["dead"] else "")
        else:
            state = _render("board_untried")
        lines.append(_render("board_row", step=entry["step"], tokens=_shown(entry["tokens"]),
                             heartbeats=_shown(entry["heartbeats"]), state=state))
    return lines


# --- the ideas tool -----------------------------------------------------------------------------------------------


def query(rows: list[dict], anchor: str | None, tactic: str | None) -> list[str]:
    """Distinct changes tried on a step (by its hash) and/or with a tactic word, grouped with counts and best effect."""
    word = (tactic or "").strip().lower()

    def matches(row: dict) -> bool:
        if row["harness"]:
            return False
        if anchor is not None and anchor not in row["anchors"]:
            return False
        if word:
            shown = " ".join([*row["removed"], *row["added"], row["move"], *(row["change"] or {}).values()]).lower()
            return word in shown
        return True

    found = [row for row in rows if matches(row)]
    groups: dict[str, list[dict]] = {}
    for row in found:
        groups.setdefault(row["sig"], []).append(row)
    ranked = sorted(groups.values(), key=lambda group: (-sum(row["status"] in ("kept", "win") for row in group), -len(group)))
    numbers = text.numbers()
    lines = []
    for group in ranked[: numbers["idea_query_rows"]]:
        best = max(group, key=lambda row: (row["status"] in ("kept", "win"), _gain(row)))
        status = next(name for name in ("kept", "win", "dead", "failed", "pending") if any(row["status"] == name for row in group))
        order = sorted(group, key=lambda row: (row["status"] not in ("kept", "win"), -int(row["id"][1:])))
        lines.append(_render("query_row", change=_change(best), count=len(group), status=_render(f"status_{status}"),
                             effect=_effect(best) or "-", ids=" ".join(row["id"] for row in order[: numbers["idea_query_ids"]])))
    if len(ranked) > numbers["idea_query_rows"]:
        lines.append(_render("more", count=len(ranked) - numbers["idea_query_rows"]))
    return lines


def lookup(board: dict, name: str) -> list[str]:
    """One idea: its kind, owner, status, attempts and best, then its newest attempts."""
    idea = board["by_id"].get(name.strip().upper())
    if idea is None:
        return [_render("idea_unknown", target=name)]
    limit = text.numbers()["idea_query_rows"]
    lines = [_render("idea_line", idea=_ref(idea), kind=idea["kind"], owner=_owner(idea),
                     status=_render(f"idea_status_{idea['status']}"), count=idea["attempts"],
                     best=_standing_text(idea["best_row"], idea["measure"]))]
    attempts = [row for row in idea["rows"] if not row["harness"]]
    lines += [_render("idea_attempt", node=row["node"], outcome=row["outcome"], effect=_effect(row) or "-")
              for row in attempts[-limit:]]
    return lines


def full_view(directory: Path, actor: str) -> list[str]:
    """The actor's whole view as it stands, with no delivery state: every line its role can see, then the steps of
    the run best."""
    from arena import orchestration

    rows, jobs, board = _snapshot(directory)
    job = next((item for item in jobs.values() if item["actor"] == actor), None)
    role = job["role"] if job and actor != "sol" else "sol"
    costs = lambda proof_id: campaign.step_costs(directory, proof_id)  # noqa: E731
    items = _items(board, rows, jobs, role, job["label"] if job else None, {}, lambda: orchestration.run_best(directory),
                   costs, 0.0)
    lines = [item[4] for item in sorted(items, key=lambda item: (item[0], item[1]))]
    node = orchestration.run_best(directory)
    if node is not None:
        lines += board_lines(board_entries(rows, board, node, costs(node.proof_id)), node)
    return lines or [_render("view_none")]


def ideas_tool(run_id: str, request: dict) -> dict:
    """The `ideas` tool: nothing sent gives the caller's whole view; `idea` (an id such as I3) looks one idea up;
    `step` (node + step, default node: the caller's focus) and/or `tactic` look up what was tried there."""
    from arena import reply, tools

    directory = campaign.run_dir(run_id)
    if not request:
        return {"ok": True, "text": "\n".join(full_view(directory, reply.current_actor()))}
    step, tactic, node_ref, name = (request.get(key) for key in ("step", "tactic", "node", "idea"))
    if set(request) - {"node", "step", "tactic", "idea"} or not (step or tactic or name) or (name and (step or tactic or node_ref)) \
            or not all(isinstance(value, str) or value is None for value in (step, tactic, node_ref, name)):
        return {"ok": False, "category": "invalid_input", "text": _render("query_bad")}
    if name:
        return {"ok": True, "text": "\n".join(lookup(_snapshot(directory)[2], name))}
    anchor = target = None
    if step:
        try:
            node = tools._node(run_id, node_ref or tools._focus_ref(run_id))
            anchor = next(item.hash for item in node.steps if item.id == step)
        except (ValueError, StopIteration, KeyError):
            return {"ok": False, "category": "invalid_input",
                    "text": _render("query_unknown", target=f"{node_ref or ''} {step}".strip())}
        target = f"{node.id} {step}"
    lines = query(sync(directory), anchor, tactic)
    if not lines:
        return {"ok": True, "text": _render("query_none")}
    return {"ok": True, "text": "\n".join([_render("query_head", target=target or tactic), *lines])}
