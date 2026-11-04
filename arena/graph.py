"""Pure candidate graph operations shared by the worker and frontier.

The graph ledger adds ``edge`` events for lineage, ``route`` events for frozen
text signatures, ``focus`` events for the current filing point, ``stall`` audit
events for each stall fire, and ``step_goals`` for before/after states. The
archive and stall helpers are pure projections; ``map_view`` leaves effort and
open-hole rows empty for later tickets.
"""

from __future__ import annotations

import json
import re
import textwrap
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from functools import cache

from arena import goalstate, text
from arena.routes import proof_body
from arena.routes import signature as route_signature
from arena.run_control import committed_history
from arena.salvage import fill_cost
from arena.salvage import holes as find_holes
from arena.steps import Step, hdr_index, split_steps, step_range


def _replace_step_range(proof: str, first: Step, last: Step, replacement: str) -> str:
    if hdr_index(proof.split("\n")) is None:
        body = proof_body(proof)
        delimiter = proof.find(":=")
        start = proof.find(body, delimiter + 2) if body else delimiter + 2
        if start < 0:
            start = delimiter + 2
        original = proof[start:]
        value = textwrap.dedent(replacement).strip("\n")
        if first.indent:
            value = "\n".join(" " * first.indent + line if line.strip() else line for line in value.split("\n"))
        if original.endswith("\n") and value and not value.endswith("\n"):
            value += "\n"
        return proof[:start] + value
    lines = proof.splitlines(keepends=True)
    start, end = first.first_line - 1, last.last_line
    original = "".join(lines[start:end])
    ends_with_newline = original.endswith("\n")
    replacement_lines = textwrap.dedent(replacement).strip("\n").split("\n")
    indent = " " * first.indent
    body = "\n".join(indent + line if line.strip() else line for line in replacement_lines)
    if ends_with_newline:
        body += "\n"
    return "".join(lines[:start]) + body + "".join(lines[end:])


def splice_text(proof: str, spec: str, text: str) -> str:
    steps = split_steps(proof)
    first, last = step_range(steps, spec)
    return _replace_step_range(proof, first, last, text)


def merge_steps(base: str, takes: list[dict]) -> str:
    result = base
    seen: set[str] = set()
    for take in takes:
        ident = take["step"]
        if ident in seen:
            raise ValueError(f"duplicate step {ident}")
        seen.add(ident)
        target = next((step for step in split_steps(result) if step.id == ident), None)
        if target is None:
            raise ValueError(f"base has no step {ident}")
        donor = next((step for step in split_steps(take["text"]) if step.id == ident), None)
        if donor is None:
            raise ValueError(f"donor has no step {ident}")
        result = _replace_step_range(result, target, target, donor.text)
    return result


def _lines_of(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if len(line.strip()) >= 6 and line.strip() != "by"]


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _lines_of(a), _lines_of(b), autojunk=False).ratio()


def measured_parent(texts: list[tuple[str, str]], text: str) -> tuple[str | None, float]:
    """Return the closest id among the 20 most recent earlier proofs; ties favor recency."""
    best_id, best_score = None, 0.0
    for proof_id, earlier in texts[-20:]:
        score = similarity(earlier, text)
        if score >= best_score:
            best_id, best_score = proof_id, score
    return best_id, best_score


def toolchain_verdicts(history: list[dict]) -> dict[str, dict]:
    """Saved proof id to its latest decided `toolchain_check` event (status pass or fail); an inconclusive check is
    no verdict."""
    found: dict[str, dict] = {}
    for event in history:
        if event.get("kind") == "toolchain_check" and event.get("status") in ("pass", "fail"):
            found[event["proof_id"]] = event
    return found


def failed_toolchains(verdict: dict | None) -> dict[str, str]:
    """Version to first error line for each toolchain a verdict found failing; empty without a failing verdict."""
    if not verdict or verdict.get("status") != "fail":
        return {}
    errors = verdict.get("errors") or {}
    return {version: errors.get(version, "") for version, status in (verdict.get("versions") or {}).items()
            if status == "fail"}


def _missing_fields(event: dict, keys: tuple[str, ...]) -> list[str]:
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    missing = list(data.get("missing") or [])
    for key in keys:
        if event.get(key) in (None, "") and key not in missing and data.get(key) in (None, ""):
            missing.append(key)
    return missing


def _attempt_view(event: dict) -> dict:
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    return {
        "attempt_id": event.get("event_id"),
        "operation_id": event.get("operation_id"),
        "actor_id": event.get("actor_id"),
        "session_id": event.get("session_id"),
        "tool_call_id": event.get("tool_call_id") or data.get("tool_call_id"),
        "job_id": event.get("job_id") or data.get("job_id"),
        "request_id": event.get("request_id") or data.get("request_id"),
        "evaluation_id": event.get("evaluation_id") or data.get("evaluation_id"),
        "relation": data.get("relation"),
        "operation": data.get("operation"),
        "inputs": data.get("inputs") or [],
        "named_parent": data.get("named_parent"),
        "artifact": data.get("artifact"),
        "missing": _missing_fields(event, ("tool_call_id",)),
    }


def _derivation_view(event: dict) -> dict:
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    return {
        "source": "derivation",
        "type": data.get("relation"),
        "parents": event.get("parents") or [],
        "exact": data.get("relation") == "exact",
        "relation": data.get("relation"),
        "named_parent": data.get("named_parent"),
        "operation": data.get("operation"),
        "inputs": data.get("inputs") or [],
        "artifact": data.get("artifact"),
        "operation_id": event.get("operation_id"),
        "actor_id": event.get("actor_id"),
        "missing": _missing_fields(event, ("tool_call_id",)),
    }


def _edge_derivations(edge: dict | None) -> list[dict]:
    if not edge:
        return []
    missing = [key for key in ("actor_id", "session_id", "tool_call_id", "operation_id") if key not in edge]
    return [
        {
            "source": "edge",
            "type": edge.get("type"),
            "parents": edge.get("from") or [],
            "exact": bool(edge.get("exact")),
            "relation": "exact" if edge.get("exact") else edge.get("type"),
            "named_parent": edge.get("named_parent"),
            "operation": edge.get("operation"),
            "inputs": [],
            "artifact": None,
            "missing": missing,
        }
    ]


def _missing_attempt() -> dict:
    missing = ["attempt_id", "actor_id", "session_id", "tool_call_id", "operation_id"]
    return {
        "attempt_id": None,
        "operation_id": None,
        "actor_id": None,
        "session_id": None,
        "tool_call_id": None,
        "relation": None,
        "operation": None,
        "inputs": [],
        "named_parent": None,
        "artifact": None,
        "missing": missing,
    }


@dataclass
class Node:
    id: str
    proof_id: str
    status: str
    origin: str
    score: float | None
    verified: bool
    tokens: int | None
    heartbeats: int | None
    versions: dict[str, bool]
    edge: dict | None
    steps: list[Step]
    depth: int
    route: str | None
    signature: dict
    label: str
    holes: list[dict]
    proof_text: str
    attempts: list[dict] = field(default_factory=list)
    derivations: list[dict] = field(default_factory=list)
    toolchain_fail: dict[str, str] = field(default_factory=dict)  # version -> first error line, from a toolchain check


_FROM_HISTORY_CACHE: dict[tuple, "Graph"] = {}


@dataclass
class Graph:
    nodes: list[Node]
    focus: str | None
    order: list[str]
    stall_events: list[dict]

    @classmethod
    def from_history(
        cls,
        history: list[dict],
        read_text: Callable[[str], str | None],
        *,
        committed_operations: set[str] | frozenset[str] = frozenset(),
    ) -> Graph:
        """Project legacy history and only receipt-backed operation events. One tool call projects the same
        history ~20 times, so the projection is cached on the whole history's content and the receipts."""
        key = (json.dumps(history, sort_keys=True, default=str), frozenset(committed_operations))
        hit = _FROM_HISTORY_CACHE.get(key)
        if hit is None:
            if len(_FROM_HISTORY_CACHE) >= 8:
                _FROM_HISTORY_CACHE.clear()
            hit = _FROM_HISTORY_CACHE[key] = cls._project(history, read_text, committed_operations=committed_operations)
        return hit

    @classmethod
    def _project(
        cls,
        history: list[dict],
        read_text: Callable[[str], str | None],
        *,
        committed_operations: set[str] | frozenset[str] = frozenset(),
    ) -> Graph:
        history = committed_history(history, committed_operations)
        total_versions = len((history[0].get("versions") if history else None) or [1])
        verdicts = toolchain_verdicts(history)
        proof_ids: list[str] = []
        entries: dict[str, dict] = {}
        evaluations: dict[str, list[tuple[str, dict]]] = {}
        probe_results: dict[str, dict] = {}
        edges: dict[str, dict] = {}
        attempts: dict[str, list[dict]] = {}
        derivations: dict[str, list[dict]] = {}
        step_goals: dict[str, list[dict]] = {}
        routes: dict[str, str] = {}
        labels: dict[str, str] = {}
        candidate_number = probe_number = 0
        stall_events: list[dict] = []
        focus = None
        for event in history:
            kind = event.get("kind")
            if kind == "candidate":
                proof_id = event["proof_id"]
                if proof_id not in entries:
                    proof_ids.append(proof_id)
                    candidate_number += 1
                    labels[proof_id] = f"#{candidate_number}"
                entries[proof_id] = event
            elif kind == "probe":
                proof_id = event["proof_id"]
                if proof_id not in entries:
                    proof_ids.append(proof_id)
                    entries[proof_id] = {"origin": "model"}
                    probe_number += 1
                    labels[proof_id] = f"p{probe_number}"
                probe_results[proof_id] = event["result"]
            elif kind == "evaluation":
                evaluations.setdefault(event["proof_id"], []).append((event["mode"], event["result"]))
            elif kind == "edge":
                edges.setdefault(event["proof_id"], event)
            elif kind == "attempt":
                proof_id = event.get("proof_id")
                if proof_id:
                    attempts.setdefault(proof_id, []).append(_attempt_view(event))
            elif kind == "derivation":
                proof_id = event.get("proof_id")
                if proof_id:
                    derivations.setdefault(proof_id, []).append(_derivation_view(event))
            elif kind == "focus":
                focus = event["proof_id"]
            elif kind == "stall":
                stall_events.append({key: event.get(key) for key in ("root", "count", "mode", "target")})
            elif kind == "route":
                routes[event["proof_id"]] = event["route"]
            elif kind == "step_goals" and isinstance(event.get("goals"), list):
                step_goals[event["proof_id"]] = event["goals"]

        ids = {proof_id: f"n{index}" for index, proof_id in enumerate(proof_ids, 1)}
        nodes: list[Node] = []
        depths: dict[str, int] = {}
        for proof_id in proof_ids:
            candidates = evaluations.get(proof_id, [])
            ranked = []
            for mode, result in candidates:
                compat = result.get("compat") or {}
                status = (
                    "full"
                    if mode == "full"
                    and len(compat) == total_versions
                    and all(v.get("passed") for v in compat.values())
                    else ("primary" if next(iter(compat.values()), {}).get("passed") else "fail")
                )
                score = _score(result)
                ranked.append((status, score, result))
            full = [item for item in ranked if item[0] == "full"]
            primary = [item for item in ranked if item[0] == "primary"]
            best = (
                max(full, key=lambda item: item[1] if item[1] is not None else -1)
                if full
                else (
                    max(primary, key=lambda item: item[1] if item[1] is not None else -1)
                    if primary
                    else (ranked[-1] if ranked else None)
                )
            )
            result = best[2] if best else probe_results.get(proof_id, {})
            proof = read_text(proof_id) or ""
            hole_rows = find_holes(proof, result.get("goals") or [])
            passed_primary = next(iter((result.get("compat") or {}).values()), {}).get("passed", False)
            has_sorry = re.search(r"\bsorry\b", proof) is not None
            status = (
                "closed"
                if goalstate.closed(result) and not has_sorry
                else "sketch"
                if passed_primary and has_sorry
                else "broken"
            )
            edge = edges.get(proof_id)
            parents = (edge or {}).get("from") or []
            depth = depths.get(parents[0], -1) + 1 if parents else 0
            depths[proof_id] = depth
            failing = failed_toolchains(verdicts.get(proof_id))
            verified = bool(best and best[0] == "full") and not failing  # a toolchain failure is never a best
            steps = split_steps(proof)
            goals_by_id = {goal.get("id"): goal for goal in step_goals.get(proof_id, [])}
            steps = [
                replace(step, before=goals_by_id[step.id].get("before"), after=goals_by_id[step.id].get("after"))
                if step.id in goals_by_id
                else step
                for step in steps
            ]
            nodes.append(
                Node(
                    ids[proof_id],
                    proof_id,
                    status,
                    entries[proof_id].get("origin", "model"),
                    None if failing or (best and version_failed(_versions(result))) else _score(result) if best else None,
                    verified,
                    result.get("tokens"),
                    result.get("heartbeat"),
                    {**_versions(result), **dict.fromkeys(failing, False)},
                    edge,
                    steps,
                    depth,
                    routes.get(proof_id),
                    route_signature(proof),
                    labels.get(proof_id, f"p{proof_id[:8]}"),
                    hole_rows,
                    proof,
                    attempts.get(proof_id) or [_missing_attempt()],
                    _edge_derivations(edge) + derivations.get(proof_id, []),
                    failing,
                )
            )
        closing_fills: dict[tuple[str, str], list[Node]] = {}
        for node in nodes:
            operation = (node.edge or {}).get("operation") or {}
            if (
                (node.edge or {}).get("type") != "filled_from"
                or not (node.edge or {}).get("exact")
                or node.status == "broken"
            ):
                continue
            hole_id, fill = operation.get("hole"), operation.get("text", "")
            sources = (node.edge or {}).get("from") or []
            if not hole_id or len(sources) != 1 or find_holes(fill, []):
                continue
            closing_fills.setdefault((sources[0], hole_id), []).append(node)
        for node in nodes:
            if node.status != "sketch":
                continue
            for hole in node.holes:
                hole_id = f"{node.id}.h{hole['index']}"
                fills = closing_fills.get((node.proof_id, hole_id), [])
                ordered = sorted(
                    fills,
                    key=lambda fill: (
                        fill_cost(((fill.edge or {}).get("operation") or {}).get("text", "")),
                        nodes.index(fill),
                    ),
                )
                hole.update(
                    id=hole_id,
                    status="filled" if ordered else "open",
                    filled_by=ordered[0].id if ordered else None,
                    fills=[fill.id for fill in ordered],
                )
        return cls(nodes, focus, [node.id for node in nodes], stall_events)


def _versions(result: dict) -> dict[str, bool]:
    return {version: bool(value.get("passed")) for version, value in (result.get("compat") or {}).items()}


def version_failed(versions: dict[str, bool]) -> bool:
    return any(not passed for passed in versions.values())


def shown_status(node: Node) -> str:
    """A node's status as the map and replies show it: a proof failing a required version is never "closed"."""
    return "ineligible" if node.status == "closed" and version_failed(node.versions) else node.status


def _score(result: dict) -> float | None:
    metrics = result.get("metrics") or {}
    value = metrics.get("proxy")
    return value if value is not None else metrics.get("estimated_proxy")


@dataclass
class Cell:
    route: str
    depth_bucket: str
    status: str
    node: Node
    visits: int
    letter: str


def depth_bucket(depth: int) -> str:
    if depth <= 2:
        return "0-2"
    if depth <= 7:
        return "3-7"
    if depth <= 15:
        return "8-15"
    return "16+"


def quality(node: Node) -> float | None:
    if node.status == "broken":
        return None
    if node.score is not None:
        return node.score
    if node.status == "closed":
        return 0.0
    if node.status == "sketch":
        return -1.0 - len(node.holes)
    return None


def archive(graph: Graph) -> list[Cell]:
    """Return first-seen route/depth/status cells and their best non-broken node."""
    cells: dict[tuple[str, str, str], Cell] = {}
    for node in graph.nodes:
        score = quality(node)
        if score is None or node.route is None:
            continue
        key = (node.route, depth_bucket(node.depth), node.status)
        cell = cells.get(key)
        if cell is None:
            letter = _cell_letter(len(cells))
            cells[key] = Cell(*key, node, 1, letter)
        else:
            cell.visits += 1
            current_quality = quality(cell.node)
            if current_quality is not None and score > current_quality:
                cell.node = node
    return list(cells.values())


def _cell_letter(index: int) -> str:
    """Excel-style letters keep cell names stable beyond the first alphabet."""
    result = ""
    while True:
        index, remainder = divmod(index, 26)
        result = chr(65 + remainder) + result
        if index == 0:
            return result
        index -= 1


def keeps(graph: Graph) -> list[Node]:
    """Nodes whose score strictly exceeds every earlier scored node."""
    result: list[Node] = []
    best: float | None = None
    for node in graph.nodes:
        if node.score is not None and (best is None or node.score > best):
            result.append(node)
            best = node.score
    return result


def _descends_from(graph: Graph, ancestor: str, node: Node, by_id: dict[str, Node] | None = None) -> bool:
    """Follow each node's first recorded parent to test lineage membership."""
    if by_id is None:
        by_id = {item.proof_id: item for item in graph.nodes}
    current = node
    seen: set[str] = set()
    while current.proof_id not in seen:
        seen.add(current.proof_id)
        parents = (current.edge or {}).get("from") or []
        if not parents:
            return False
        parent = parents[0]
        if parent == ancestor:
            return True
        current = by_id.get(parent)
        if current is None:
            return False
    return False


def stall_fires(graph: Graph, m: int) -> list[dict]:
    """Replay every lineage-scoped fire from the node sequence alone."""
    if not isinstance(m, int) or isinstance(m, bool) or m <= 0:
        raise ValueError(text.render("messages/errors.stall_threshold"))
    if not graph.nodes:
        return []
    keep_ids = {node.proof_id for node in keeps(graph)}
    root = graph.nodes[0].proof_id
    count = 0
    fires: list[tuple[str, int, str, int]] = []
    lineage = {root}
    for index, node in enumerate(graph.nodes):
        if node.proof_id in keep_ids:
            root, count = node.proof_id, 0
            lineage = {root}
            continue
        parents = (node.edge or {}).get("from") or []
        if parents and parents[0] in lineage:
            lineage.add(node.proof_id)
            count += 1
            if count >= m:
                fires.append((root, count, node.proof_id, index + 1))
                count = 0
    return [{"root": fire_root, "count": fire_count, "after": after} for fire_root, fire_count, after, _ in fires]


def stall_target(graph: Graph, fired: dict, mode: str) -> Cell | None:
    """Choose a different archive region, while excluding cells descended from the stalled root."""
    if mode not in ("best_other_cell", "least_visited", "map_only"):
        raise ValueError(text.render("messages/errors.stall_target", mode=mode))
    if mode == "map_only":
        return None
    by_id = {node.proof_id: node for node in graph.nodes}
    candidates = [
        cell
        for cell in archive(graph)
        if cell.node.proof_id != fired["root"] and not _descends_from(graph, fired["root"], cell.node, by_id)
    ]
    if not candidates:
        return None
    # A different route is a different starting point: prefer it whenever one exists.
    root = by_id.get(fired["root"])
    other_routes = [cell for cell in candidates if root is None or cell.route != root.route]
    if other_routes:
        candidates = other_routes

    def cell_quality(cell: Cell) -> float:
        value = quality(cell.node)
        assert value is not None
        return value

    if mode == "best_other_cell":
        return min(candidates, key=lambda cell: (-cell_quality(cell), cell.letter))
    return min(candidates, key=lambda cell: (cell.visits, cell.letter))


def map_view(graph: Graph, effort: list[dict] | None = None, reference: tuple[int, int] | None = None) -> dict:
    """Hidden JSON map projection over the archive and its currently open sketch holes.

    Edges name parents by node id. The pinned original is its own `reference` row (with the published
    `reference` tokens and heartbeats when known), not a recent row: it has no evaluation of its own.
    """
    node_ids = {node.proof_id: node.id for node in graph.nodes}
    original = next((node for node in graph.nodes if node.origin == "reference"), None)
    scored = [node for node in graph.nodes if node.score is not None]
    best_node = max(scored, key=lambda node: node.score) if scored else None
    best = (
        {
            "node": best_node.id,
            "label": best_node.label,
            "score": best_node.score,
            "tokens": best_node.tokens,
            "heartbeats": best_node.heartbeats,
            "versions": best_node.versions,
        }
        if best_node
        else None
    )
    archive_rows = [
        {
            "letter": cell.letter,
            "route": cell.route,
            "depth_bucket": cell.depth_bucket,
            "status": shown_status(cell.node) if cell.node.status == cell.status else cell.status,
            "node": cell.node.id,
            "label": cell.node.label,
            "score": cell.node.score,
            "tokens": cell.node.tokens,
            "heartbeats": cell.node.heartbeats,
            "visits": cell.visits,
        }
        for cell in archive(graph)
    ]
    # Each recent node shows its own status (closed, sketch, broken: the words the skill defines), so a node that
    # holds a route letter is never also called discarded.
    recent = [
        {
            "node": node.id,
            "label": node.label,
            "edge": (node.edge or {}).get("type"),
            "from": [node_ids.get(parent, parent) for parent in (node.edge or {}).get("from") or []],
            "status": shown_status(node),
            "score": node.score,
            "tokens": node.tokens,
            "heartbeats": node.heartbeats,
        }
        for node in [item for item in graph.nodes if item is not original][-8:]
    ]
    reference_row = (
        {
            "node": original.id,
            "tokens": reference[0] if reference else original.tokens,
            "heartbeats": reference[1] if reference else original.heartbeats,
        }
        if original is not None
        else None
    )
    open_holes = [
        {
            "node": node.id,
            "label": node.label,
            "hole": hole["id"],
            "line": hole["line"],
            # The full goal: the reply keeps its case tag and target line, which a prefix cut would lose.
            "goal": hole["goal"] or None,
        }
        for cell in archive(graph)
        if cell.node.status == "sketch"
        for node in [cell.node]
        for hole in node.holes
        if hole["status"] == "open"
    ]
    return {
        "best": best,
        "reference": reference_row,
        "archive": archive_rows,
        "recent": recent,
        "effort": effort or [],
        "open": open_holes,
    }


def changed_lines(old: str, new: str) -> int:
    """Count changed source lines, charging a replacement for the larger side."""
    return sum(
        max(old_end - old_start, new_end - new_start)
        for tag, old_start, old_end, new_start, new_end in SequenceMatcher(
            None, old.splitlines(), new.splitlines(), autojunk=False
        ).get_opcodes()
        if tag != "equal"
    )


def effort_table(graph: Graph, step_tables: dict[str, dict], focus: Node | None = None) -> list[dict]:
    """Project attempts and gains onto each step of the best scored node, or of `focus` when given."""
    from arena.prices import snippet_tokens

    scored = [node for node in graph.nodes if node.score is not None]
    if not scored:
        return []
    best = focus or max(scored, key=lambda node: node.score)
    best_rows = step_tables.get(best.proof_id, {}).get("rows", [])
    if not best_rows:
        return []
    by_id = {node.proof_id: node for node in graph.nodes}
    result = []
    for step_index, step in enumerate(best.steps):
        variants: set[str] = set()
        replacements: list[int] = []
        latest_gain: int | None = None
        for node_index, node in enumerate(graph.nodes):
            if node is best or node.origin == "reference":
                continue
            matcher = SequenceMatcher(
                None,
                [item.hash for item in best.steps],
                [item.hash for item in node.steps],
                autojunk=False,
            )
            varied = False
            for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
                if tag == "equal" or not (old_start <= step_index < old_end):
                    continue
                varied = True
                old_steps = best.steps[old_start:old_end]
                new_steps = node.steps[new_start:new_end]
                if node.status == "closed" and len(old_steps) == len(new_steps) == 1:
                    replacements.append(
                        (snippet_tokens(new_steps[0].text) - snippet_tokens(old_steps[0].text), node.id)
                    )
                parent_ids = (node.edge or {}).get("from") or []
                parent = by_id.get(parent_ids[0]) if parent_ids else None
                if (
                    node.status == "closed"
                    and node.score is not None
                    and parent is not None
                    and parent.score is not None
                    and node.score > parent.score
                ):
                    latest_gain = node_index
            if varied:
                variants.add(node.proof_id)
        result.append(
            {
                "step": step.id,
                "at_stake": best_rows[step_index]["pts_if_gone"],
                "tokens": best_rows[step_index].get("tokens"),
                "heartbeats": best_rows[step_index].get("incl_hb"),
                "variants": len(variants),
                # The shortest compiling replacement and the node that holds it, so the model can read it.
                "best_dtok": min(replacements)[0] if replacements else None,
                "best_dtok_node": min(replacements)[1] if replacements else None,
                "last_gain": len(graph.nodes) - 1 - latest_gain if latest_gain is not None else None,
            }
        )
    return result


def common_base(left: str, right: str, parents: dict[str, list[str]]) -> dict:
    @cache
    def ancestors(node: str) -> frozenset[str]:
        found = {node}
        for parent in parents[node]:
            found.update(ancestors(parent))
        return frozenset(found)

    shared = ancestors(left) & ancestors(right)
    maximal = [node for node in shared if not any(node != other and node in ancestors(other) for other in shared)]
    if len(maximal) != 1:
        return {"base": None, "reason": "ambiguous_common_base" if maximal else "no_common_base"}
    return {"base": maximal[0], "reason": None}


def _edits(base: list[str], variant: list[str]) -> list[dict]:
    matcher = SequenceMatcher(None, base, variant, autojunk=False)
    return [
        {"start": start, "end": end, "replacement": variant[other_start:other_end]}
        for tag, start, end, other_start, other_end in matcher.get_opcodes()
        if tag != "equal"
    ]


def edit_fingerprint(base: str, variant: str) -> set[str]:
    original = base.splitlines(keepends=True)
    return {
        "".join(original[edit["start"] : edit["end"]]) + "→" + "".join(edit["replacement"])
        for edit in _edits(original, variant.splitlines(keepends=True))
    }


def _conflict(a: dict, b: dict) -> bool:
    if a["start"] == a["end"] and b["start"] == b["end"]:
        return a["start"] == b["start"]
    if a["start"] == a["end"]:
        return b["start"] <= a["start"] < b["end"]
    if b["start"] == b["end"]:
        return a["start"] <= b["start"] < a["end"]
    return max(a["start"], b["start"]) < min(a["end"], b["end"])


def merge_text(base: str, left: str, right: str) -> dict:
    """Three-way line merge; reject ambiguity and preserve exact bytes."""
    base_lines = base.splitlines(keepends=True)
    left_edits = _edits(base_lines, left.splitlines(keepends=True))
    right_edits = _edits(base_lines, right.splitlines(keepends=True))
    details = {"left_edits": left_edits, "right_edits": right_edits}
    if not left_edits or not right_edits:
        return {**details, "text": None, "reason": "no_independent_edits"}
    if any(_conflict(a, b) for a in left_edits for b in right_edits):
        return {**details, "text": None, "reason": "overlapping_edits"}
    edits = sorted(left_edits + right_edits, key=lambda edit: (edit["start"], edit["end"]))
    output: list[str] = []
    cursor = 0
    for edit in edits:
        output.extend(base_lines[cursor : edit["start"]])
        output.extend(edit["replacement"])
        cursor = edit["end"]
    output.extend(base_lines[cursor:])
    text = "".join(output)
    if text in (left, right):
        return {**details, "text": None, "reason": "duplicate_parent"}
    return {**details, "text": text, "reason": None}


def merge_offers(graph: Graph, ids: set[str]) -> list[tuple[str, str, str, list[str]]]:
    """Verified sibling pairs (one of them in `ids`) that change disjoint steps of one parent:
    (left, right, parent, changed steps)."""
    by_proof = {node.proof_id: node for node in graph.nodes}
    verified = [node for node in graph.nodes if node.verified and (node.edge or {}).get("from")]

    def changed(parent: Node, node: Node) -> set[str]:
        old = {step.id: step.hash for step in parent.steps}
        return {step.id for step in node.steps if old.get(step.id) != step.hash}

    offers = []
    for index, left in enumerate(verified):
        for right in verified[index + 1 :]:
            if not ids & {left.id, right.id}:
                continue
            sources = (left.edge or {}).get("from") or []
            if sources != (right.edge or {}).get("from") or len(sources) != 1 or sources[0] not in by_proof:
                continue
            parent = by_proof[sources[0]]
            left_steps, right_steps = changed(parent, left), changed(parent, right)
            if left_steps and right_steps and not left_steps & right_steps:
                steps = sorted(left_steps | right_steps, key=lambda ident: (len(ident), ident))
                offers.append((left.id, right.id, parent.id, steps))
    return offers


def ranked_frontier(nodes: list[dict]) -> list[dict]:
    """Rank exploration priority separately from verified proof quality."""
    eligible = [node for node in nodes if node.get("status") in ("full", "primary") and node.get("decision") != "park"]
    best = max((node.get("local_proxy") or 0 for node in eligible if node["status"] == "full"), default=0)
    result = []
    for node in eligible:
        quality = 40 * max(0, min(1, (node.get("local_proxy") or 0) / best)) if best else 0
        novelty = 20 * max(0, min(1, node.get("novelty", 0.5)))
        underexplored = 20 / (1 + len(node.get("children", [])))
        mergeability = min(20, 5 * node.get("merge_partners", 0))
        saturation = min(40, 6 * node.get("attempts_since_gain", 0))
        components = {
            "quality": round(quality, 2),
            "novelty": round(novelty, 2),
            "underexplored": round(underexplored, 2),
            "mergeability": mergeability,
            "saturation": -saturation,
        }
        result.append(
            {
                "proof_id": node["id"],
                "status": node["status"],
                "local_proxy": node.get("local_proxy"),
                "tokens": node.get("tokens"),
                "priority": components,
                "priority_total": round(sum(components.values()), 2),
            }
        )
    result.sort(
        key=lambda row: (
            row["status"] != "full",
            -row["priority_total"],
            row["tokens"] if row["tokens"] is not None else 10**9,
            row["proof_id"],
        )
    )
    return result
