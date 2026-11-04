"""The orchestrator's view of delegate, jobs, cancel and await_results: short lines with `jobN` and `nN` ids.

The full result stays in the tool's details for the harness; only this text reaches the model."""

from __future__ import annotations

from pathlib import Path

from arena import campaign, ideas, orchestration, text

TOOLCHAIN_CARD = "S89-automation-options-across-versions"  # pushed with a toolchain failure notice


def _render(key: str, **values) -> str:
    return text.render(f"replies/team.{key}", **values)


def _anchor(anchor: dict | None) -> str:
    anchor = anchor or {}
    if isinstance(anchor.get("nodes"), list):
        return _render("anchor_merge", nodes=", ".join(anchor["nodes"]))
    if anchor.get("hole"):
        return _render("anchor_hole", hole=anchor["hole"])
    steps = anchor.get("steps")
    if isinstance(steps, list) and len(steps) == 2:
        return _render("anchor_steps", node=anchor.get("node", "n?"), first=steps[0], last=steps[1])
    return _render("anchor_node", node=anchor.get("node", "n?"))


def _node(node) -> str:
    if node.score is None:
        return _render("node_unscored", node=node.id)
    return _render("node_scored", node=node.id, score=round(node.score, 2))


def _reject(result: dict) -> str:
    if result.get("hint"):
        return _render("reject", hint=result["hint"])
    return _render("reject_bare", reason=result.get("reason") or result.get("category") or "rejected")


def render(action: str, result: dict, directory: Path) -> str:
    if result.get("ok") is False:
        return _reject(result)
    labels = orchestration.job_labels(directory)

    def job(job_id) -> str:
        return labels.get(job_id, str(job_id))

    if action == "delegate":
        state = result.get("state", "?")
        if result.get("messaged") and not result.get("reused"):
            line = _render("delegate_messaged", job=job(result.get("job_id")))
        elif result.get("reused"):
            line = _render("delegate_reused", job=job(result.get("job_id")), state=state)
        elif result.get("resumed"):
            line = _render("delegate_resumed", job=job(result.get("job_id")), state=state)
        else:
            line = _render("delegate_started", job=job(result.get("job_id")), state=state,
                           scope=result.get("scope", "?"), anchor=_anchor(result.get("anchor")))
        history = orchestration._history(directory)
        found = ideas.idea_for_operation(ideas.derive(history, ideas.sync(directory), ideas.job_table(history)),
                                         result.get("operation_id"))
        return f"{line} {text.render('replies/ideas.noted', id=found)}" if found else line
    if action == "card":
        saved = _render("card_saved", version=result.get("version"))
        return f"{saved} {orchestration.card_floor_text(result.get('unmeasured') or [])}" if result.get("floor") else saved
    if action == "cancel":
        return _render("cancel_done", job=job(result.get("job_id")), state=result.get("state", "?"))
    if action == "jobs":
        return _jobs(result, directory, job)
    if action == "await_results":
        return _await(result, directory, job)
    raise ValueError(f"no team reply for {action}")


def _take(sent: dict, kind: str, fingerprint: object, calls: int) -> bool:
    """True when this notice is new for sol: its fingerprint changed. Records the send in `sent` (kind to
    fingerprint and the sol call count at the send)."""
    last = sent.get(kind)
    if last is not None and last["fp"] == fingerprint:
        return False
    sent[kind] = {"fp": fingerprint, "call": calls}
    return True


def notices(directory: Path, bucket: dict, action: str | None) -> tuple[list[str], list[str]]:
    """The merge-started, shorter-node and idea board notices new for sol since its last tool call, as (kinds, lines).

    The idea board view (see ideas.lines_from) is the delta since sol's previous turn, so each change is said once."""
    sent = bucket.setdefault("notices", {})
    calls = bucket.get("calls", 0)
    kinds: list[str] = []
    lines: list[str] = []
    digest = ideas.lines_for(directory, "sol", bucket)[1]
    if digest:
        kinds.append("ideas")
        lines += digest
    for item in orchestration.merge_jobs(directory):
        if item["creator"] == "harness" and _take(sent, f"merge_started:{item['job_id']}", True, calls):
            kinds.append("merge_started")
            lines.append(_render("merge_started", job=item["label"], nodes=", ".join(item["nodes"])))
    for item in orchestration.harness_islands(directory):
        if _take(sent, f"gap_started:{item['job_id']}", True, calls):
            kinds.append("gap_started")
            lines.append(_render("gap_started", job=item["label"]))
    for item in orchestration.token_short(directory):
        steps = _costly_steps(directory, item["proof_id"])
        if steps and _take(sent, f"token_short:{item['node']}", True, calls):
            if "token_short" not in kinds:
                kinds.append("token_short")
            lines.append(_render("token_short", node=item["node"], saved=item["saved"], best=item["best"],
                                 tokens=item["tokens"], heartbeats=item["heartbeats"],
                                 steps=steps))
    # Helpers get this as a compile-reply fact, but follow their briefs; sol can turn it into a job.
    found = orchestration.shorter_loser(orchestration.proof_nodes(directory).values())
    if found and _take(sent, f"merge_hint:{found[1].id}", True, calls):
        best, other = found
        kinds.append("merge_hint")
        from arena.prices import fmt_hb, fmt_signed

        lines.append(_render("merge_hint", node=other.id, best=best.id, tokens=other.tokens,
                             dtokens=fmt_signed(other.tokens - best.tokens), hb=fmt_hb(other.heartbeats),
                             dhb=fmt_signed(other.heartbeats - best.heartbeats)))
    for item in orchestration.job_problems(directory):
        if item["kind"] == "failed":
            if _take(sent, f"job_failed:{item['job_id']}", item["activation_id"], calls):
                kinds.append("job_failed")
                lines.append(_render("job_failed", job=item["label"], error=item["error"] or "-"))
            continue
        # A queued job is named once it is still queued on a later call than the one that first saw it.
        first = sent.setdefault(f"queued_seen:{item['activation_id']}", {"call": calls})["call"]
        if calls > first and _take(sent, f"job_queued:{item['job_id']}", item["activation_id"], calls):
            kinds.append("job_queued")
            lines.append(_render("job_queued", job=item["label"]))
    fail_lines = toolchain_lines(directory, sent, calls)
    if fail_lines:
        kinds.insert(0, "toolchain_fail")  # first: the best cannot be submitted until it compiles everywhere
        lines[:0] = fail_lines
    return kinds, lines


def toolchain_lines(directory: Path, sent: dict, calls: int, actor: str = "sol") -> list[str]:
    """The notice for a candidate that out-scores the best but fails a listed toolchain, once per new failure for the
    actor whose `sent` ledger is given: the failing proof line and the error's first line, one notice per failing
    toolchain, then the automation-versions card when the actor has not seen it. Empty when there is no new failure."""
    import re

    failed = campaign.toolchain_failure(directory)
    if not failed or not _take(sent, "toolchain_fail", (failed["proof_id"], failed["milestone"]), calls):
        return []
    from arena.prices import fmt_hb

    nodes = orchestration.proof_nodes(directory)
    node, best = nodes.get(failed["proof_id"]), orchestration.run_best(directory)
    fallback = (_render("toolchain_fail_best", best=best.id) if best is not None
                else _render("toolchain_fail_none"))
    proof = node.proof_text.splitlines() if node else []
    notices = []
    for version, status in failed["versions"].items():
        if status != "fail":
            continue
        error = " ".join(str(failed["errors"].get(version, "")).split())
        found = re.match(r"line \d+ \(proof line (\d+)\):\s*(.*)", error)  # log
        number = int(found.group(1)) if found else 0
        error = (found.group(2) if found else error)[: text.numbers()["toolchain_error_chars"]]
        where = (_render("toolchain_fail_line", n=number, line=proof[number - 1].strip())
                 if 0 < number <= len(proof) and proof[number - 1].strip() else "")
        notices.append(_render("toolchain_fail", node=node.id if node else failed["proof_id"][:8],
                               tokens=node.tokens if node else "-", hb=fmt_hb(node.heartbeats) if node else "-",
                               version=version, error=error or "-", where=where, fallback=fallback))
    from arena import patterns

    return notices + patterns.failure_card(directory, actor, TOOLCHAIN_CARD)


def _costly_steps(directory: Path, proof_id: str) -> str:
    """The node's costliest steps with their tokens and heartbeats, by points at stake; empty while no step has a
    measured heartbeat figure (the heartbeat island advice built on it waits for the profile)."""
    from arena import campaign, reply

    try:
        rows = campaign.step_costs(directory, proof_id)[: text.numbers()["token_short_steps"]]
    except (OSError, ValueError, KeyError):
        rows = []
    if all(row["heartbeats"] is None for row in rows):
        return ""
    return ", ".join(_render("token_short_step", step=row["step"], tokens=reply.shown(row["tokens"]),
                             heartbeats=reply.shown(row["heartbeats"])) for row in rows)


def sol_notices(run_id: str, action: str, result: dict) -> dict:
    """Add sol's new notices to a tool reply's `context`; the text the model reads is unchanged. Workers get no
    notices."""
    from arena import reply

    if reply.current_actor() != "sol" or not isinstance(result, dict):
        return result
    with reply._delivery_lock(run_id):
        state = reply._load(run_id)
        bucket = reply._bucket(state, "sol")
        bucket["calls"] = bucket.get("calls", 0) + 1
        kinds, lines = notices(campaign.run_dir(run_id), bucket, action)
        reply._write_actor(run_id, "sol", bucket, state)
    return reply.add_context(result, [["", *lines]], kinds) if lines else result


def _jobs(result: dict, directory: Path, job) -> str:
    found = result.get("jobs") or []
    if not found:
        return _render("jobs_none")
    nodes = orchestration.proof_nodes(directory)
    used = sum(1 for item in found if item.get("occupies_slot") and item.get("scope") != "merge")
    merge = "running" if any(item.get("occupies_slot") and item.get("scope") == "merge" for item in found) else "free"
    lines = [_render("jobs_head", used=used, slots=orchestration._MODEL_SLOTS, merge=merge)]
    cards = {row["job_id"]: row for row in orchestration.current_cards(directory).values() if row.get("job_id")}
    for item in found:
        saved = [nodes[f["proof_id"]] for f in item.get("findings") or [] if f.get("proof_id") in nodes]
        scored = [node for node in saved if node.score is not None]
        top = max(scored, key=lambda node: node.score) if scored else (saved[-1] if saved else None)
        listed = _render("nodes_summary", count=len(saved), best=_node(top)) if top else _render("nodes_none")
        if item.get("scope") in ("island", "trim"):
            lines.append(orchestration.island_line(directory, item["job_id"], job(item["job_id"]), item.get("state", "?")))
        else:
            lines.append(_render("job_line", job=job(item["job_id"]), state=item.get("state", "?"),
                                 scope=item.get("scope", "?"), anchor=_anchor(item.get("anchor")), nodes=listed))
        lines.append(_render("job_task", task=" ".join(str(item.get("task", "")).split())))
        ask = orchestration.message_state(directory, item["job_id"]) if item.get("state") in orchestration._live_states else None
        if ask:
            lines.append(_render("job_open_ask", ask=ask["text"][: text.numbers()["open_ask_chars"]],
                                 status=text.render(f"replies/team.message_{ask['status']}")))
        card = cards.get(item["job_id"])
        shown = [f"{name}: {' '.join(card['fields'][name].split())}" for name in ("focus", "asks")
                 if card and card["fields"].get(name)]
        if shown:
            lines.append(_render("job_card", fields=" | ".join(shown)))
    return "\n".join(lines)


def _saved_summary(result: dict, directory: Path, event: dict, job) -> str:
    snapshot = next((item for item in result.get("jobs") or [] if item.get("job_id") == event.get("job_id")), {})
    nodes = orchestration.proof_nodes(directory)
    saved = [nodes[f["proof_id"]] for f in snapshot.get("findings") or [] if f.get("proof_id") in nodes]
    if not saved:
        return _render("await_cancel_empty", job=job(event.get("job_id")), state=event["state"])
    scored = [node for node in saved if node.score is not None]
    best = _node(max(scored, key=lambda node: node.score)) if scored else _node(saved[0])
    return _render("await_cancel_summary", job=job(event.get("job_id")), state=event["state"],
                   count=len(saved), best=best)


def _await(result: dict, directory: Path, job) -> str:
    reason = result.get("wake_reason")
    if reason == "timeout":
        items = [text.render("replies/await_results.timeout_job", job_id=job(item["job_id"]), state=item["state"],
                             quiet=round((item.get("quiet_s") or 0) / 60))
                 for item in result.get("quiet_jobs") or []]
        return text.render("replies/await_results.timeout", minutes=round(orchestration.await_timeout_s() / 60),
                           jobs="; ".join(items) or "none")
    lines = [_render("await_head")] if result.get("events") else []
    events = result.get("events") or []
    per_node = {}
    for event in events:
        if event.get("type") in ("worker_finding", "verification"):
            per_node.setdefault((event.get("job_id"), event.get("node")), []).append(event)
    done = set()
    for event in events:
        kind = event.get("type")
        node = event.get("node") or "n?"
        if event.get("score") is not None:
            node = _render("node_scored", node=node, score=round(event["score"], 2))
        if kind in ("worker_finding", "verification"):
            key = (event.get("job_id"), event.get("node"))
            if key in done:
                continue
            done.add(key)
            group = per_node[key]
            score = next((e["score"] for e in group if e.get("score") is not None), None)
            if score is not None:
                node = _render("node_scored", node=event.get("node") or "n?", score=round(score, 2))
            checks = [e for e in group if e.get("type") == "verification"]
            saved = any(e.get("type") == "worker_finding" for e in group)
            args = {"job": job(event.get("job_id")), "node": node}
            if saved and checks:
                lines.append(_render("await_finding_checked", state=checks[-1].get("state"), **args))
            elif saved:
                lines.append(_render("await_finding", **args))
            else:
                lines.append(_render("await_check", state=checks[-1].get("state"), **args))
        elif kind == "card":
            lines.append(_render("await_card", job=job(event.get("job_id")), version=event.get("version")))
        elif kind == "run_stop":
            lines.append(_render("await_stopped"))
        elif event.get("state"):
            key = "await_settled_reason" if event.get("reason") else "await_settled"
            lines.append(_render(key, job=job(event.get("job_id")), state=event["state"],
                                 **({"reason": event["reason"]} if event.get("reason") else {})))
            if event["state"] == "cancelled" or (event["state"] == "failed" and not event.get("report")):
                lines.append(_saved_summary(result, directory, event, job))
            elif event.get("report"):
                lines.append(_render("await_report", job=job(event.get("job_id")), report=" ".join(event["report"].split())))
    if reason == "run_stopped" and not any(event.get("type") == "run_stop" for event in result.get("events") or []):
        lines.append(_render("await_stopped"))
    if reason == "no_pending_work":
        lines.append(_render("await_no_work"))
    live = [item for item in result.get("jobs") or [] if item.get("state") in orchestration._live_states]
    if live and reason != "no_pending_work":
        lines.append(_render("await_running", jobs=", ".join(job(item["job_id"]) for item in live)))
        lines += [orchestration.island_line(directory, item["job_id"], job(item["job_id"]), item["state"])
                  for item in live if item.get("scope") in ("island", "trim")]
    return "\n".join(lines) or _render("await_no_work")
