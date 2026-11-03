"""Serve static graph assets and live run data on loopback only.

One run: the candidate graph at `/` (dashboard at `/dashboard.html`). Several runs (more than one
ID, or `--match` with a glob over run IDs that is re-scanned on every request, so new runs appear
while a matrix starts them): a hub at `/` with a filterable run table; clicking a row opens its dashboard in a closable tab, each
showing that run's dashboard from `/run/<id>/dashboard.html` (graph at `/run/<id>/`).

Per-run data: graph.json, dashboard.json, langfuse.json. Langfuse is queried server-side with the
keys in ~/.pi/agent/langfuse.json (never sent to the browser) and cached; `--no-langfuse` disables it.

    uv run arena-dashboard serve --match 'v6*'
"""

from __future__ import annotations

import fnmatch
import json
import re
import signal
import sys
import threading
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from arena_legacy_runs.summary import configured_cap

from arena.campaign import run_dir
from arena_dashboard.graph_state import graph_state
from arena_dashboard.ideas_view import ideas_block, read_cost_events
from arena_dashboard.viewer_data import (
    Langfuse,
    _stamp,
    _stamps,
    campaign_of,
    card_payload,
    hub_row,
    node_calls,
    read_jsonl,
    run_dashboard,
    run_end,
)

ASSETS = Path(__file__).resolve().parent / "graph_viewer"


def _clip(text, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def slim_probes(payload: dict, history: list[dict]) -> list[dict]:
    """Probes for the graph: one small row each (no diagnostics dump), with the harness route the
    ledger assigned to the probe's proof and a pass / skeleton / fail verdict.

    `skeleton` is a probe that compiles but still contains `sorry`: a valid proof skeleton whose
    holes are the next goals. A probe whose proof id later became a candidate is left to the node."""
    nodes = {node["id"] for node in payload.get("nodes", [])}
    routes = {e["proof_id"]: e.get("route") for e in history if e.get("kind") == "route" and e.get("proof_id")}
    rows = []
    for probe in payload.get("probes") or []:
        identifier = probe.get("proof_id")
        if not identifier or identifier in nodes:
            continue
        result = probe.get("result") or {}
        compat = result.get("compat") or {}
        first = next(iter(compat.values()), {}) if compat else {}
        diagnostics = first.get("diagnostics") or []
        sorry = any("sorry" in str(d.get("message", "")) for d in diagnostics if isinstance(d, dict))
        passed = bool(compat) and all(v.get("passed") for v in compat.values())
        goals = first.get("goals") or []
        counts = first.get("diagnostic_counts")
        headlines = first.get("error_headlines") or [
            d.get("message") for d in diagnostics if isinstance(d, dict) and d.get("severity") == "error"
        ]
        rows.append(
            {
                "proof_id": identifier,
                "node": probe.get("node"),
                "parent": probe.get("parent"),
                "ts": probe.get("ts"),
                "route": routes.get(identifier),
                "status": "skeleton" if passed and sorry else "pass" if passed else "fail",
                "tokens": result.get("tokens"),
                "heartbeat": first.get("heartbeats"),
                "goals": len(goals),
                "first_goal": _clip(goals[0].get("goals") if goals and isinstance(goals[0], dict) else "", 600),
                "errors": counts.get("errors") if isinstance(counts, dict) else None,
                "headlines": [_clip(h, 220) for h in headlines[:3]],
                "errors_full": [
                    {
                        "line": d.get("proof_line"), "file_line": d.get("file_line"), "column": d.get("column"),
                        "message": str(d.get("message", ""))[:900], "source": d.get("source_line_text"),
                    }
                    for d in diagnostics if isinstance(d, dict) and d.get("severity") == "error"
                ],
                "result": {
                    "tokens": result.get("tokens"),
                    "compat": {v: {"passed": bool(r.get("passed"))} for v, r in compat.items()},
                },
            }
        )
    return rows


LINEAGE_EDGES = frozenset({"edited_from", "filled_from", "merged_from", "salvaged_from"})


def recorded_lineage(payload: dict, directory: Path, history: list[dict], graph: dict | None = None) -> None:
    """Parents as the graph recorded them. The ledger names the best node as parent of a draft compiled without one;
    here such a draft is a root, a draft filed under the focus keeps that link as `filed_under`, and every probe names
    the actor whose attempt made it."""
    from arena.orchestration import proof_nodes

    graph = proof_nodes(directory) if graph is None else graph
    actors: dict[str, str] = {}
    for row in history:
        if row.get("kind") == "attempt" and row.get("proof_id") and row.get("actor_id"):
            actors.setdefault(row["proof_id"], row["actor_id"])

    def lineage(edge: dict | None) -> tuple[list[str], str | None]:
        edge = edge or {}
        sources = list(edge.get("from") or edge.get("parents") or [])
        if edge.get("type") in LINEAGE_EDGES:
            return sources, None
        return [], sources[0] if edge.get("type") == "filed_under_focus" and sources else None

    for item in payload.get("nodes", []):
        node = graph.get(item["id"])
        if node is None:
            continue
        item["parents"], item["filed_under"] = lineage(node.edge)
        item["derivations"] = [{**d, "parents": lineage(d)[0]} for d in node.derivations] or [{"parents": item["parents"]}]
    for probe in payload.get("probes", []):
        node = graph.get(probe["proof_id"])
        if node is not None:
            parents, probe["filed_under"] = lineage(node.edge)
            probe["parent"] = parents[0] if parents else None
        probe["actor_id"] = actors.get(probe["proof_id"])


# A live run's ledger changes every few seconds, so file stamps never let a cache hit, and rebuilding a large graph
# takes seconds (v7-check4 Binius: graph 5.8 s, dashboard 4.8 s, polled by every open tab). Each run's payloads are
# rebuilt at most once per MEMO_SECONDS; concurrent requests for the same payload wait for one build.
MEMO_SECONDS = 10.0
_MEMO: dict[tuple[str, str], tuple[float, bytes]] = {}
_MEMO_LOCKS: dict[tuple[str, str], threading.Lock] = {}
_MEMO_GUARD = threading.Lock()


def enrich_lineage(payload: dict, directory: Path, history: list[dict], graph: dict | None = None) -> None:
    """Per node and probe: the graph's holes and label, the named and the measured parent (as proof ids), and for a
    probe its proof text, its salvage record and the failed probe it was salvaged from. Read from the ledger only."""
    from arena.orchestration import proof_nodes

    graph = proof_nodes(directory) if graph is None else graph
    salvage = {e["proof_id"]: e for e in history if e.get("kind") == "salvage" and e.get("proof_id")}
    salvaged_from = {e["sketch_id"]: e["proof_id"] for e in salvage.values() if e.get("sketch_id")}
    for item in [*payload.get("nodes", []), *payload.get("probes", [])]:
        identifier = item.get("id") or item.get("proof_id")
        node = graph.get(identifier)
        edge = (node.edge if node else None) or {}
        item["named_parent"] = edge.get("named_parent")
        item["measured_parent"] = edge.get("measured_parent")
        item["measured_similarity"] = edge.get("measured_similarity")
        item["label"] = node.label if node else None
        item["holes"] = [
            {"id": h.get("id") or "", "goal": _clip(h.get("goal"), 400), "status": h.get("status") or "open", "fills": list(h.get("fills") or [])}
            for h in (node.holes if node else [])
        ]
        item["step_count"] = len(node.steps) if node else None
    for probe in payload.get("probes", []):
        path = directory / "proofs" / f"{probe['proof_id']}.lean"
        probe["proof"] = path.read_text(encoding="utf-8") if path.is_file() else ""
        record = salvage.get(probe["proof_id"])
        probe["salvage"] = record and {
            k: record.get(k) for k in ("status", "compiles", "rounds", "kept", "sketch_id", "seconds")
        }
        probe["salvaged_from"] = salvaged_from.get(probe["proof_id"])


def job_roles(delegations: list[dict]) -> dict[str, dict]:
    """Worker actor id to its job's role (trim, token island, HB island, family island, proof, step) and first task."""
    names = {"tokens": "token island", "heartbeats": "HB island"}
    roles: dict[str, dict] = {}
    for row in delegations:
        actor = row.get("worker_actor_id")
        if not actor or actor in roles or not row.get("scope"):
            continue
        scope = row["scope"]
        role = names.get(row.get("objective"), "family island") if scope == "island" else scope
        roles[actor] = {"role": role, "task": row.get("task")}
    return roles


PAYLOAD_FILES = (
    "ledger.jsonl", "cost-ledger.jsonl", "events.jsonl", "trace-journal.jsonl", "control.jsonl", "result.json",
    "summary.json", "run-config.json", "submission.json", "ideas.jsonl", "packet.txt",
)
PAYLOAD_DIRS = ("proofs", "session")
DISK_PAYLOAD_FORMAT = 1


def payload_stamps(directory: Path) -> list:
    """What a finished run's graph.json / dashboard.json are built from: the run's files and the two directories it
    reads per-file, plus the scores files that name the target to beat. JSON-comparable. cost.json is left out: the
    summary rewrites it from the ledger on every build, so its stamp changes after each one."""
    stamps = [*_stamps(directory, PAYLOAD_FILES), *_stamps(directory, PAYLOAD_DIRS)]
    scores = sorted(directory.parent.glob("*/submission-final/scores.json"))
    stamps.append([[f.parent.parent.name, _stamp(f)] for f in scores])
    return json.loads(json.dumps(stamps))


def _disk_payload_path(run_id: str, kind: str, directory: Path) -> Path | None:
    """runs/cache/dashboard/<run_id>.<kind>.json for runs under the arena runs root; never inside a run dir."""
    from arena.engine import RUNS_ROOT

    if directory.parent != RUNS_ROOT / "pi-budget":
        return None
    return RUNS_ROOT / "cache" / "dashboard" / f"{run_id}.{kind}.json"


def _load_disk_payload(path: Path | None, stamps: list) -> bytes | None:
    """The saved body when its header (first line) carries the same format and stamps; anything else is a miss."""
    if path is None:
        return None
    try:
        header, _, body = path.read_bytes().partition(b"\n")
        saved = json.loads(header)
        if saved["format"] != DISK_PAYLOAD_FORMAT or saved["stamps"] != stamps or saved["size"] != len(body):
            return None
        return body
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _save_disk_payload(path: Path | None, stamps: list, body: bytes) -> None:
    if path is None:
        return
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        header = json.dumps({"format": DISK_PAYLOAD_FORMAT, "stamps": stamps, "size": len(body)}).encode()
        tmp.write_bytes(header + b"\n" + body)
        tmp.replace(path)
    except (OSError, TypeError, ValueError):
        tmp.unlink(missing_ok=True)


def memo_json(kind: str, run_id: str, build, seconds: float = MEMO_SECONDS) -> bytes:
    """The payload bytes, rebuilt at most once per `seconds`. A finished run's payload is also kept on disk, keyed on
    its files' stamps, so a restarted server or an expired memo serves it without building."""
    key = (kind, run_id)
    with _MEMO_GUARD:
        lock = _MEMO_LOCKS.setdefault(key, threading.Lock())
    with lock:
        hit = _MEMO.get(key)
        if hit and time.monotonic() - hit[0] < seconds:
            return hit[1]
        disk = None
        if kind in ("graph", "dashboard"):
            directory = run_dir(run_id)
            if run_end(directory)["finished"]:
                stamps = payload_stamps(directory)
                disk = _disk_payload_path(run_id, kind, directory)
                body = _load_disk_payload(disk, stamps)
                if body is not None:
                    _MEMO[key] = (time.monotonic(), body)
                    return body
        body = json.dumps(build(), ensure_ascii=False).encode()
        if disk is not None:
            _save_disk_payload(disk, stamps, body)
        _MEMO[key] = (time.monotonic(), body)
        return body


def card_json(run_id: str, langfuse: Langfuse | None) -> bytes:
    """A hub row, rebuilt at most once per MEMO_SECONDS; hub_row itself freezes finished runs."""
    return memo_json("card", run_id, lambda: run_card(run_id, langfuse))


def _request_amount(event: dict) -> Decimal:
    amount = event.get("usd")
    if isinstance(amount, str):
        return Decimal(amount)
    return Decimal(str(amount))


def _read_spend(directory: Path, events: list[dict]) -> dict:
    """One total. Control rows are read, never repaired or rewritten."""
    if (directory / "control.jsonl").is_file():
        from arena.run_control import _control_rows, _spend_view

        state = _spend_view(directory, _control_rows(directory))
        return {
            "total": state["total"],
            "by_actor": state["by_actor"],
            "by_job": state["by_job"],
            "accounting": state["accounting"],
            "authority": "control.jsonl",
        }
    from arena.spend import counted_settles

    rows, unknown = counted_settles(events)
    charged = Decimal("0")
    by_actor: dict[str, Decimal] = {}
    by_job: dict[str, Decimal] = {}
    for event in rows:
        amount = _request_amount(event)
        charged += amount
        if event.get("actor_id"):
            by_actor[event["actor_id"]] = by_actor.get(event["actor_id"], Decimal("0")) + amount
        if event.get("job_id"):
            by_job[event["job_id"]] = by_job.get(event["job_id"], Decimal("0")) + amount
    return {
        "total": format(charged, "f"),
        "by_actor": {key: format(value, "f") for key, value in by_actor.items()},
        "by_job": {key: format(value, "f") for key, value in by_job.items()},
        "accounting": "unknown" if unknown else "known",
        "authority": "cost-ledger.jsonl",
    }


def graph_payload(run_id: str) -> dict:
    payload = graph_state(run_id)
    directory = run_dir(run_id)
    ledger = read_jsonl(directory / "ledger.jsonl")
    payload["probes"] = slim_probes(payload, ledger)
    from arena.orchestration import proof_nodes

    nodes = proof_nodes(directory)  # one projection of the ledger for both passes
    recorded_lineage(payload, directory, ledger, nodes)
    enrich_lineage(payload, directory, ledger, nodes)
    payload["cards"] = card_payload(directory)
    charged = 0.0
    pi_embedded = 0.0
    parts = {"input": 0.0, "output": 0.0, "cache_read": 0.0, "cache_write": 0.0}
    names = {"input": "input", "output": "output", "cacheRead": "cache_read", "cacheWrite": "cache_write"}
    costs = []
    journal = directory / "cost-ledger.jsonl"
    cost_events: list[dict] = []
    if journal.exists():
        for line in journal.read_text().splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                cost_events.append(event)
    from arena.spend import counted_settles

    for event in counted_settles(cost_events)[0]:
        usd = float(event["usd"])
        charged += usd
        pi_embedded += float(event.get("pi_embedded_cost_usd") or 0)
        for key, value in (event.get("ledger_components_usd") or {}).items():
            if key in names:
                parts[names[key]] += float(value)
        tokens = event.get("tokens") or {}
        # Cache hit rate: cache_read over every prompt token (input + cache_read + cache_write).
        prompt = tokens.get("input", 0) + tokens.get("cache_read", 0) + tokens.get("cache_write", 0)
        ts = event.get("ts")
        costs.append(
            {
                "number": len(costs) + 1,
                "spent_usd": charged,
                "request_usd": usd,
                "parts": dict(parts),
                "tokens": tokens,
                "reuse_pct": 100 * tokens.get("cache_read", 0) / prompt if prompt else None,
                # The cost journal stamps milliseconds; the candidate ledger uses seconds.
                "ts": ts / 1000 if ts and ts > 1e11 else ts,
            }
        )
    payload["cost_timeline"] = costs
    payload["ideas"] = ideas_block(directory, (payload.get("cards") or {}).get("run_start"), cost_events)
    payload["spend"] = _read_spend(directory, cost_events)
    spent = float(Decimal(payload["spend"]["total"]))
    payload["cost"] = {
        "spent_usd": spent,
        "pi_embedded_usd": pi_embedded,
        "authority": payload["spend"]["authority"],
    }
    payload["cost_timeline_authority"] = "cost-ledger.jsonl"
    payload["baseline"] = baseline_point(payload)
    give_reference_its_numbers(payload)
    config = directory / "run-config.json"
    payload["limit_usd"] = configured_cap(json.loads(config.read_text())) if config.exists() else None
    payload["models"] = run_models(directory)
    from arena.orchestration import _delegations, worker_job_labels

    jobs = worker_job_labels(directory)
    roles = job_roles(_delegations(directory))
    for actor in payload.get("actors") or []:
        actor["job"] = jobs.get(actor["actor_id"])
        actor.update(roles.get(actor["actor_id"], {}))
    payload["target"] = target_to_beat(payload.get("theorem"), directory.parent)
    report = directory / "cost.json"
    payload["cost_report"] = json.loads(report.read_text()) if report.exists() else {}
    if "pi_embedded_estimate" not in payload["cost_report"]:
        embedded_total = 0.0
        priced_entries = 0
        missing_entries = 0
        for session_file in (directory / "session").glob("*.jsonl"):
            for line in session_file.read_text().splitlines():
                entry = json.loads(line)
                usage = (entry.get("message") or {}).get("usage") or entry.get("usage") or {}
                if not usage.get("totalTokens"):
                    continue
                cost = (usage.get("cost") or {}).get("total")
                if isinstance(cost, (int, float)):
                    embedded_total += cost
                    priced_entries += 1
                else:
                    missing_entries += 1
        payload["cost_report"]["pi_embedded_estimate"] = {
            "usd": embedded_total,
            "priced_entries": priced_entries,
            "missing_entries": missing_entries,
        }
    return payload


def run_models(directory: Path) -> dict:
    """The model behind the orchestrator role (run-config `model`) and behind workers (run-config `worker_model`)."""
    try:
        config = json.loads((directory / "run-config.json").read_text())
    except (OSError, json.JSONDecodeError):
        return {"orchestrator": None, "worker": None}
    return {"orchestrator": config.get("model"), "worker": config.get("worker_model")}


def target_to_beat(theorem: str | None, runs_root: Path) -> dict | None:
    """Our latest submission's number for this theorem: the newest runs/pi-budget/*/submission-final/scores.json
    (by mtime) that has the row. scores.json holds proxy and source only; tokens and heartbeats come from the
    source run's submission.json when the source is a run."""
    if not theorem:
        return None
    files = sorted(runs_root.glob("*/submission-final/scores.json"), key=lambda f: f.stat().st_mtime, reverse=True)
    for file in files:
        try:
            row = json.loads(file.read_text()).get(theorem)
        except (OSError, json.JSONDecodeError, AttributeError):
            continue
        if not isinstance(row, dict) or row.get("proxy") is None:
            continue
        source = str(row.get("source") or "")
        tokens = heartbeats = None
        try:
            made = json.loads((runs_root / source.split(" ")[0] / "submission.json").read_text())
            if made.get("proxy") == row["proxy"]:
                tokens, heartbeats = made.get("tokens"), made.get("heartbeats")
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
        return {"proxy": row["proxy"], "tokens": tokens, "heartbeats": heartbeats, "source": source,
                "submission": file.parent.parent.name}
    return None


def baseline_point(payload: dict) -> dict | None:
    """The original proof (node #1) as evaluation 0: published tokens and heartbeats, every version
    passing, so every score chart starts where the run started."""
    reference = next((node for node in payload.get("nodes", []) if node.get("origin") == "reference"), None)
    if not reference or not payload.get("theorem"):
        return None
    try:
        from arena.scoring import reference as published

        tokens, heartbeats = published(payload["theorem"])
    except (ValueError, ImportError, KeyError):
        return None
    return {
        "number": 0,
        "proof_id": reference["id"],
        "mode": "reference",
        "status": "full",
        "tokens": tokens,
        "heartbeat": heartbeats,
        "local_proxy": round(100 / 3, 2),
        "is_reference": True,
    }


def give_reference_its_numbers(payload: dict) -> None:
    """Node #1 (the original proof) is never evaluated by the model; show its published tokens and
    heartbeats and the 33.33 baseline instead of "unevaluated"."""
    point = payload.get("baseline")
    node = next((n for n in payload.get("nodes", []) if n.get("origin") == "reference"), None)
    if not point or not node or node.get("tokens") is not None:
        return
    node.update(
        {
            "status": "full",
            "tokens": point["tokens"],
            "heartbeat": point["heartbeat"],
            "local_proxy": point["local_proxy"],
        }
    )


VIEWER_FILES = {
    "": ("index.html", "text/html; charset=utf-8"),
    "index.html": ("index.html", "text/html; charset=utf-8"),
    "app.js": ("app.js", "text/javascript; charset=utf-8"),
    "highlight.js": ("highlight.js", "text/javascript; charset=utf-8"),
    "calls.js": ("calls.js", "text/javascript; charset=utf-8"),
    "popup.js": ("popup.js", "text/javascript; charset=utf-8"),
    "ideas.js": ("ideas.js", "text/javascript; charset=utf-8"),
    "ideas.css": ("ideas.css", "text/css; charset=utf-8"),
    "style.css": ("style.css", "text/css; charset=utf-8"),
    "dashboard.html": ("dashboard.html", "text/html; charset=utf-8"),
    "dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
    "charts.js": ("charts.js", "text/javascript; charset=utf-8"),
    "dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
}
HUB_FILES = {
    "": ("hub.html", "text/html; charset=utf-8"),
    "index.html": ("hub.html", "text/html; charset=utf-8"),
    "hub.js": ("hub.js", "text/javascript; charset=utf-8"),
    "hub.css": ("hub.css", "text/css; charset=utf-8"),
}


class Runs:
    """The runs a server shows: explicit IDs plus any run directory matching a glob."""

    def __init__(self, run_ids: list[str], pattern: str | None = None):
        self.explicit = list(dict.fromkeys(run_ids))
        self.pattern = pattern

    @property
    def hub(self) -> bool:
        return self.pattern is not None or len(self.explicit) != 1

    def ids(self) -> list[str]:
        found = list(self.explicit)
        if self.pattern:
            root = run_dir("x").parent
            for path in sorted(root.iterdir()) if root.is_dir() else []:
                if (
                    fnmatch.fnmatchcase(path.name, self.pattern)
                    and path.name not in found
                    and (path / "ledger.jsonl").exists()
                ):
                    found.append(path.name)
        return found


def run_card(run_id: str, langfuse: Langfuse | None = None) -> dict:
    """One hub row per run: cheap status from files the run writes (see arena.viewer_data)."""
    directory = run_dir(run_id)
    row = hub_row(run_id, directory, campaign_of(run_id, directory.parent))
    row["langfuse_url"] = langfuse.session_url(run_id) if langfuse else None
    row["target"] = target_to_beat(row.get("theorem"), directory.parent)
    return row


def dashboard_payload(run_id: str) -> dict:
    directory = run_dir(run_id)
    payload = run_dashboard(run_id, directory)
    theorem = (payload.get("summary") or {}).get("theorem") or (payload.get("config") or {}).get("theorem")
    payload["target"] = target_to_beat(theorem, directory.parent)
    payload["ideas"] = ideas_block(directory, payload.get("started"), read_cost_events(directory))
    return payload


def run_dashboard_start(run_id: str) -> float | None:
    from arena_dashboard.viewer_data import _start_end

    return _start_end(run_dir(run_id))[0]


def assets_version() -> str:
    """Changes whenever a viewer asset is edited, so an already-open page can notice it runs stale code."""
    return str(max((f.stat().st_mtime_ns for f in ASSETS.iterdir() if f.is_file()), default=0))


def handler_for(runs: Runs | str, langfuse: Langfuse | None = None):
    if isinstance(runs, str):
        runs = Runs([runs])

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def send(self, body: bytes, content_type: str) -> None:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Assets-Version", assets_version())
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; frame-src 'self'; frame-ancestors 'self'",
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def viewer(self, run_id: str, rest: str) -> None:
            node_match = re.fullmatch(r"node/([A-Za-z0-9._-]+)\.json", rest)
            experiment_match = re.fullmatch(r"experiment/([A-Za-z0-9._:-]+)\.json", rest)
            if rest == "graph.json":
                self.send(memo_json("graph", run_id, lambda: graph_payload(run_id)), "application/json; charset=utf-8")
            elif rest == "dashboard.json":
                self.send(
                    memo_json("dashboard", run_id, lambda: dashboard_payload(run_id)),
                    "application/json; charset=utf-8",
                )
            elif rest == "langfuse.json":
                started = run_dashboard_start(run_id)
                body = (
                    langfuse.session(run_id, started, refresh="refresh=1" in self.path)
                    if langfuse
                    else {"available": False, "disabled": True, "error": "Langfuse is not configured for this server", "run_id": run_id}
                )
                self.send(json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8")
            elif rest in VIEWER_FILES:
                filename, content_type = VIEWER_FILES[rest]
                self.send((ASSETS / filename).read_bytes(), content_type)
            elif experiment_match:
                from arena import experiments

                body = experiments.retrieve(run_id, experiment_match.group(1)) or {"missing": experiment_match.group(1)}
                self.send(json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8")
            elif node_match:
                node_id = node_match.group(1)
                if ".." in node_id:
                    self.send_error(404)
                else:
                    body = node_calls(run_dir(run_id), node_id)
                    self.send(json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8")
            else:
                self.send_error(404)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            try:
                if not runs.hub:
                    self.viewer(runs.ids()[0], path.lstrip("/"))
                    return
                if path == "/runs.json":
                    body = b"[" + b",".join(card_json(run_id, langfuse) for run_id in runs.ids()) + b"]"
                    self.send(body, "application/json; charset=utf-8")
                    return
                match = re.fullmatch(r"/run/([A-Za-z0-9._-]+)(/(.*))?", path)
                if match:
                    if match[1] not in runs.ids():
                        self.send_error(404, "Unknown run")
                    elif match[2] is None:
                        # Relative asset URLs need the trailing slash.
                        self.send_response(301)
                        self.send_header("Location", f"/run/{match[1]}/")
                        self.end_headers()
                    else:
                        self.viewer(match[1], match[3])
                    return
                rest = path.lstrip("/")
                if rest in HUB_FILES:
                    filename, content_type = HUB_FILES[rest]
                    self.send((ASSETS / filename).read_bytes(), content_type)
                else:
                    self.send_error(404)
            except (BrokenPipeError, ConnectionResetError):
                # The browser closed the connection (refresh, tab closed); nothing is left to answer.
                return
            except (OSError, ValueError, KeyError) as error:
                try:
                    self.send_error(500, str(error))
                except (BrokenPipeError, ConnectionResetError):
                    return

    return Handler


def execute(
    run_ids: list[str],
    match: str | None = None,
    port: int = 8765,
    no_langfuse: bool = False,
    langfuse_ttl: float = 45.0,
) -> int:
    if not run_ids and not match:
        print("error: give at least one run ID or --match", file=sys.stderr)
        return 2
    runs = Runs(run_ids, match)
    langfuse = None if no_langfuse else Langfuse(ttl=langfuse_ttl)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_for(runs, langfuse))
    # Open browser connections must not keep the process alive after Ctrl+C.
    server.daemon_threads = True
    kind = "hub" if runs.hub else "viewer"
    print(
        f"Arena graph {kind}: http://127.0.0.1:{server.server_port}/ ({len(runs.ids())} run(s) now); "
        "press Ctrl+C to stop",
        flush=True,
    )

    def stop(_signum, _frame):
        raise KeyboardInterrupt

    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, stop)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the Arena graph server…", flush=True)
    finally:
        server.server_close()
        print("Stopped.", flush=True)

    return 0
