"""The candidate graph of a run, built from its ledger (the core's `graph_state`, moved here)."""

from __future__ import annotations

from arena.campaign import _cold_view, _proof_reader, _verification_outcome, events, proof_eligibility, run_dir
from arena.engine import problem, versions
from arena.graph import Graph, common_base, edit_fingerprint, merge_text, ranked_frontier
from arena.routes import progress as _route_progress
from arena.routes import route_table
from arena.run_control import committed_operation_ids


def graph_state(run_id: str) -> dict:
    directory = run_dir(run_id)
    from arena.run_control import published_history

    history = published_history(directory, events(directory))
    if not history:
        return {
            "run_id": run_id,
            "theorem": "",
            "nodes": [],
            "ledger_events": 0,
            "evaluations": 0,
            "timeline": [],
            "merge_checks": [],
            "milestones": [],
            "frontier": [],
            "probes": [],
            "routes": [],
            "route_progress": _route_progress([]),
            "focus": None,
            "job_log": [],
            "experiments": [],
            "actors": [],
        }
    theorem = history[0]["theorem"]
    total_versions = len(history[0].get("versions") or versions(problem(theorem)))
    nodes: dict[str, dict] = {}
    order: list[str] = []
    checks: list[dict] = []
    probes: list[dict] = []
    timeline: list[dict] = []
    for event in history:
        kind = event.get("kind")
        if kind == "probe":
            probes.append(
                {
                    "proof_id": event["proof_id"],
                    "parent": event.get("parent"),
                    "result": event["result"],
                    "ts": event.get("ts"),
                }
            )
        elif kind == "candidate":
            identifier = event["proof_id"]
            nodes[identifier] = {
                "id": identifier,
                "index": len(order) + 1,
                "parents": event.get("parents", []),
                "derivations": [event],
                "origin": event.get("origin", "model"),
                "hypothesis": event.get("hypothesis", ""),
                "merge": event.get("merge"),
                "evaluations": [],
                "source_versions": event.get("source_versions", []),
                "evaluator_sha256": event.get("evaluator_sha256"),
                "proof": (directory / "proofs" / f"{identifier}.lean").read_text(),
                "children": [],
                "decision": "pursue",
                "route": None,
                "eligibility": proof_eligibility(history, identifier),
                "verification": "unevaluated",
                "cold": None,
                "hypothesis_ref": event.get("hypothesis_ref"),
            }
            order.append(identifier)
        elif kind == "derivation" and event["proof_id"] in nodes:
            nodes[event["proof_id"]]["derivations"].append(event)
        elif kind == "evaluation" and event["proof_id"] in nodes:
            index = len(timeline) + 1
            nodes[event["proof_id"]]["evaluations"].append(
                {"number": index, "mode": event["mode"], "result": event["result"]}
            )
            result = event["result"]
            timeline.append(
                {
                    "number": index,
                    "proof_id": event["proof_id"],
                    "mode": event["mode"],
                    "tokens": result.get("tokens"),
                    "heartbeat": result.get("heartbeat"),
                    "local_proxy": result.get("local_proxy"),
                    "ts": event.get("ts"),
                }
            )
        elif kind == "merge_check":
            checks.append(event)
        elif kind == "route" and event["proof_id"] in nodes:
            nodes[event["proof_id"]]["route"] = event["route"]
        elif kind == "decision" and event.get("proof_id") in nodes:
            nodes[event["proof_id"]]["decision"] = event["decision"]
    best_proxy = float("-inf")
    milestones = []
    for row in timeline:
        node = nodes[row["proof_id"]]
        evaluation = next(e for e in node["evaluations"] if e["number"] == row["number"])
        result = evaluation["result"]
        compat = result.get("compat", {})
        row["status"] = (
            "full"
            if evaluation["mode"] == "full"
            and len(compat) == total_versions
            and all(version.get("passed") for version in compat.values())
            else ("primary" if next(iter(compat.values()), {}).get("passed") else "fail")
        )
        node["verification"] = row["status"]
        node["verification_outcome"] = _verification_outcome(result)
        row["outcome"] = node["verification_outcome"]
        node["cold"] = None
        if row["status"] == "full" and row["local_proxy"] is not None and row["local_proxy"] > best_proxy:
            best_proxy = row["local_proxy"]
            milestones.append(row.copy())
    for identifier, node in nodes.items():
        node["eligibility"] = proof_eligibility(history, identifier)
        cold = next(
            (
                event
                for event in reversed(history)
                if event.get("kind") == "cold_verification" and event.get("proof_id") == identifier
            ),
            None,
        )
        cold = _cold_view(directory, history, cold)
        cold_outcome = None if cold is None else cold.get("outcome") or (
            "passed" if cold.get("confirmed") else _verification_outcome(cold)
        )
        node["cold"] = True if cold_outcome == "passed" else False if cold_outcome == "proof_error" else None
        node["cold_outcome"] = cold_outcome
        node["cold_cause"] = None if cold is None else cold.get("cause")
        node["cold_retryable"] = False if cold is None else bool(cold.get("retryable"))
    fingerprints: dict[str, set[str]] = {}
    for identifier in order:
        node = nodes[identifier]
        for parent in node["parents"]:
            if parent in nodes:
                nodes[parent]["children"].append(identifier)
        full = [
            e
            for e in node["evaluations"]
            if next((row["status"] for row in timeline if row["number"] == e["number"]), "fail") == "full"
        ]
        primary = [
            e
            for e in node["evaluations"]
            if next((row["status"] for row in timeline if row["number"] == e["number"]), "fail") == "primary"
        ]
        selected = (
            max(full, key=lambda e: e["result"].get("local_proxy") or -1)
            if full
            else (
                min(primary, key=lambda e: e["result"].get("tokens") or 10**9)
                if primary
                else (node["evaluations"][-1] if node["evaluations"] else None)
            )
        )
        result = selected["result"] if selected else {}
        node["status"] = "full" if full else "primary" if primary else "fail" if selected else "unevaluated"
        node["tokens"] = result.get("tokens")
        node["heartbeat"] = result.get("heartbeat")
        node["local_proxy"] = result.get("local_proxy") if full else None
        parent_attempts = [nodes[p].get("attempts_since_gain", 0) for p in node["parents"] if p in nodes]
        node["attempts_since_gain"] = (
            0
            if node["status"] == "full" and any(m["proof_id"] == identifier for m in milestones)
            else 1 + (min(parent_attempts) if parent_attempts else 0)
        )
        first_parent = nodes.get(node["parents"][0]) if node["parents"] else None
        fingerprint = edit_fingerprint(first_parent["proof"], node["proof"]) if first_parent else {node["proof"]}
        node["novelty"] = 1.0 - max(
            (
                len(fingerprint & earlier) / len(fingerprint | earlier)
                for earlier in fingerprints.values()
                if fingerprint | earlier
            ),
            default=0.0,
        )
        fingerprints[identifier] = fingerprint
        node["merge_partners"] = 0
    checked_pairs = {tuple(sorted(check["parents"])) for check in checks}
    open_nodes = [
        node for node in nodes.values() if node["status"] in ("full", "primary") and node["decision"] != "park"
    ]
    ancestry = {node["id"]: node["parents"] for node in nodes.values()}
    reference = next((node for node in nodes.values() if node["origin"] == "reference"), None)
    for index, left in enumerate(open_nodes):
        for right in open_nodes[index + 1 :]:
            if tuple(sorted((left["id"], right["id"]))) in checked_pairs:
                continue
            common = common_base(left["id"], right["id"], ancestry)
            base = common["base"] or (reference["id"] if common["reason"] == "no_common_base" and reference else None)
            if base and merge_text(nodes[base]["proof"], left["proof"], right["proof"])["text"]:
                left["merge_partners"] += 1
                right["merge_partners"] += 1
    rows = [nodes[identifier] for identifier in order]
    ranked = ranked_frontier(rows)
    projection = Graph.from_history(
        history, _proof_reader(directory), committed_operations=committed_operation_ids(directory)
    )
    projected = {node.proof_id: node for node in projection.nodes}
    for node in rows:
        graph_node = projected.get(node["id"])
        node["node"] = graph_node.id if graph_node else None
        node["edge"] = graph_node.edge if graph_node else None
        node["attempts"] = graph_node.attempts if graph_node else []
        node["alternate_derivations"] = (
            [item for item in graph_node.derivations if item.get("source") == "derivation"] if graph_node else []
        )
    for probe_row in probes:
        graph_node = projected.get(probe_row["proof_id"])
        probe_row["node"] = graph_node.id if graph_node else None
        probe_row["edge"] = graph_node.edge if graph_node else None
    return {
        "run_id": run_id,
        "theorem": theorem,
        "nodes": rows,
        "ledger_events": len(history),
        "evaluations": len(timeline),
        "timeline": timeline,
        "merge_checks": checks,
        "milestones": milestones,
        "frontier": ranked,
        "probes": probes,
        "routes": (route_rows := route_table(history)),
        "route_progress": _route_progress(route_rows),
        "focus": projection.focus,
        "job_log": _served_jobs(history),
        "experiments": _served_experiments(history),
        "actors": _served_actors(history),
    }


_WAIT_STATUS = {"wait": "waiting", "wait_end": "wait_ended"}


def _open_waits(history: list[dict]) -> set[str]:
    """Actors whose latest `wait` has no matching `wait_end`."""
    open_waits: dict[str, str] = {}
    for event in history:
        if event.get("kind") == "wait" and event.get("actor_id"):
            open_waits[event["wait_id"]] = event["actor_id"]
        elif event.get("kind") == "wait_end":
            open_waits.pop(event.get("wait_id"), None)
    return set(open_waits.values())


def _served_jobs(history: list[dict]) -> list[dict]:
    rows = []
    for event in history:
        source = _job_source(event)
        if source is None:
            continue
        rows.append(
            {
                "source": source,
                "job_id": event.get("job_id"),
                "status": event.get("status") or event.get("state") or _WAIT_STATUS.get(event.get("kind")),
                "actor_id": event.get("actor_id"),
                "session_id": event.get("session_id"),
                "proof_id": event.get("proof_id"),
                "queue": event.get("queue_depths"),
                "activation_id": event.get("activation_id"),
                "operation_id": event.get("operation_id"),
                "event_id": event.get("event_id"),
                "phase": event.get("phase"),
                "check": event.get("job") if source == "runtime" else None,
            }
        )
    return rows


def _job_source(event: dict) -> str | None:
    if event.get("type") in ("delegation", "assignment_state"):
        return "orchestration"
    if event.get("type") == "verification":
        return "check"
    if event.get("kind") == "job":
        return "runtime"
    if event.get("kind") in ("wait", "wait_end"):
        return "wait"
    return None


def _served_experiments(history: list[dict]) -> list[dict]:
    """One row per experiment: its accepted, raw and outcome rows joined by `experiment_id`."""
    found: dict[str, dict] = {}
    for event in history:
        if event.get("kind") != "scratch":
            continue
        key = event.get("experiment_id") or event.get("code_sha256") or ""
        row = found.setdefault(key, {"experiment_id": event.get("experiment_id")})
        row["phase"] = event.get("phase")
        for field in ("actor_id", "session_id", "tool_call_id", "job_id", "code_sha256", "elapsed_ms"):
            if event.get(field) is not None:
                row[field] = event[field]
        row["proof_id"] = event.get("proof_id") or row.get("proof_id")
        at = (event.get("request") or {}).get("at")
        if at is not None:
            row["at"] = at
        note = (event.get("request") or {}).get("note")
        if note:
            row["note"] = note
        if event.get("code") and not row.get("code"):
            row["code"] = event["code"]
        if event.get("phase") == "accepted" and isinstance(event.get("ts"), (int, float)):
            row["ts"] = event["ts"]
        if event.get("phase") == "outcome":
            row["outcome"] = event.get("outcome")
            for field in ("promotion", "validity", "compatibility", "cold"):
                row[field] = event.get(field)
            rendered = event.get("rendered")
            row["headline"] = rendered[0] if isinstance(rendered, list) and rendered else event.get("diagnostic")
        else:
            row.setdefault("outcome", event.get("outcome"))
    return list(found.values())


def _served_actors(history: list[dict]) -> list[dict]:
    sessions: dict[str, set[str]] = {}
    for event in history:
        actor = event.get("actor_id")
        session = event.get("session_id")
        if not actor:
            continue
        found = sessions.setdefault(actor, set())
        if session:
            found.add(session)
    waiting = _open_waits(history)
    rows = []
    for actor, found in sessions.items():
        ordered = sorted(found)
        status = "missing" if not ordered else "recorded" if len(ordered) == 1 else "ambiguous"
        rows.append(
            {
                "actor_id": actor,
                "session_id": ordered[0] if len(ordered) == 1 else None,
                "sessions": ordered,
                "session_status": status,
                "waiting": actor in waiting,
            }
        )
    return rows
