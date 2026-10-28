"""Score server for the stock-Codex experiment: real benchmark numbers for the agent's current proof.

serve: `oob_score.py serve --theorem NAME --run-dir DIR`
best:  `oob_score.py best --run-dir DIR`
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from arena import engine  # noqa: E402
from arena.scoring import local_proxy  # noqa: E402

STANDALONE_REL_PATH = "Arena/Target.lean"
ERROR_LIMIT = 3
ERROR_CHARS = 1500


def prepare(name: str) -> dict:
    row = engine.problem(name)
    primary = engine.versions(row)[0]
    work = engine.workspace(row, *primary)
    built = engine.candidate_file(row, row["src"], *primary, truncate=True)
    text = built["text"]
    rel_path = STANDALONE_REL_PATH if engine.is_standalone(row) else row["file_path"]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=work, text=True, capture_output=True).stdout.strip()
    return {
        "name": name,
        "workspace": str(work),
        "rel_path": rel_path,
        "standalone": engine.is_standalone(row),
        "text": text,
        "prefix": text[: built["offset"]],
        "reference_proof": row["src"],
        "statement": row["statement"],
        "versions": [v for v, _ in engine.versions(row)],
        "pinned_commit": primary[1],
        "workspace_head": head,
        "workspace_head_matches_commit": head == primary[1],
    }


def extract_proof(prepared: dict, file_text: str) -> str:
    """Everything after the pinned prefix. The prefix (imports, earlier declarations) must be unchanged."""
    prefix = prepared["prefix"]
    if not file_text.startswith(prefix):
        want, have = prefix.split("\n"), file_text.split("\n")
        line = next((i for i, (a, b) in enumerate(zip(want, have, strict=False)) if a != b), min(len(want), len(have)) - 1)
        raise ValueError(f"the file before the theorem was changed; first difference at line {line + 1}")
    return file_text[len(prefix) :]


def _errors(result: dict) -> list[str]:
    items = [
        f"line {d['file_line']}: {d['message']}"[:ERROR_CHARS]
        for d in result.get("diagnostics", [])
        if d["severity"] == "error"
    ]
    if not items and result.get("error"):
        items = [str(result["error"])[:ERROR_CHARS]]
    if not items and not result.get("passed"):
        items = [(result.get("outside_target") or {}).get("first_error") or (result.get("raw_output") or "")[-ERROR_CHARS:]]
    return items[:ERROR_LIMIT]


def score(prepared: dict, request: dict, primary_only: bool = False) -> dict:
    mode = request.get("mode", "fast")
    if mode not in ("fast", "full"):
        return {"ok": False, "error": "mode must be fast or full"}
    if primary_only and mode == "full":
        return {"ok": False, "error": "this sandbox checks the primary Lean version only; run `score` without --full"}
    file_text = request.get("file_text")
    if not isinstance(file_text, str):
        return {"ok": False, "error": "file_text is required"}
    try:
        proof = extract_proof(prepared, file_text)
        result = engine.evaluate(prepared["name"], proof, mode=mode, lane="model")
    except ValueError as error:
        return {"ok": False, "error": str(error)}
    versions = {
        v: {"passed": bool(c["passed"]), "heartbeats": c.get("heartbeats") if c["passed"] else None, "errors": [] if c["passed"] else _errors(c)}
        for v, c in result["compat"].items()
    }
    heartbeats = result["heartbeat"] if versions.get(result["measured_on"], {}).get("passed") else None
    projected = None
    if heartbeats is not None and all(v["passed"] for v in versions.values()):
        projected = local_proxy(prepared["name"], result["tokens"], heartbeats, {v: {"passed": True} for v in prepared["versions"]})
    return {
        "ok": True,
        "mode": mode,
        "tokens": result["tokens"],
        "reference_tokens": result["reference_tokens"],
        "heartbeats": heartbeats,
        "proxy_if_all_pass": projected,
        "measured_on": result["measured_on"],
        "versions": versions,
        "local_proxy": result["local_proxy"],
        "note": "fast mode checks the first and measured version only" if mode == "fast" else "all versions checked",
    }


def serve(args: argparse.Namespace) -> None:
    run_dir = Path(args.run_dir).resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    prepared = prepare(args.theorem)
    (run_dir / "prepared.json").write_text(json.dumps(prepared, indent=2), encoding="utf-8")
    sock_path = run_dir / "score.sock"
    sock_path.unlink(missing_ok=True)
    log = run_dir / "score-log.jsonl"
    with socket.socket(socket.AF_UNIX) as server:
        os.chdir(run_dir)  # unix socket paths are limited to ~100 bytes: bind by relative name
        server.bind("score.sock")
        os.chmod(sock_path, 0o666)
        server.listen(4)
        print(f"listening on {sock_path}", flush=True)
        while True:  # one request at a time: Lean is heavy
            conn, _ = server.accept()
            with conn:
                started = time.time()
                try:
                    data = b""
                    while not data.endswith(b"\n"):
                        chunk = conn.recv(65536)
                        if not chunk:
                            break
                        data += chunk
                    request = json.loads(data)
                    reply = score(prepared, request, args.primary_only)
                except Exception as error:  # a bad client must not stop the server
                    request, reply = {}, {"ok": False, "error": f"{type(error).__name__}: {error}"}
                elapsed = round(time.time() - started, 2)
                entry = {
                    "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "theorem": prepared["name"],
                    "elapsed_seconds": elapsed,
                    "request": request,
                    "reply": reply,
                }
                if reply.get("ok"):
                    entry["proof"] = request["file_text"][len(prepared["prefix"]) :]
                with log.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(entry) + "\n")
                try:
                    conn.sendall((json.dumps(reply) + "\n").encode())
                except OSError:
                    pass


def best(args: argparse.Namespace) -> None:
    entries = [json.loads(line) for line in (Path(args.run_dir) / "score-log.jsonl").read_text().splitlines() if line]

    def passing(mode: str) -> list[dict]:
        return [
            e for e in entries
            if e["reply"].get("ok") and e["reply"]["mode"] == mode and all(v["passed"] for v in e["reply"]["versions"].values())
        ]

    full = [e for e in passing("full") if e["reply"].get("local_proxy") is not None]
    fast = [e for e in passing("fast") if e["reply"].get("proxy_if_all_pass") is not None]
    for label, pool, key in (("full", full, "local_proxy"), ("fast", fast, "proxy_if_all_pass")):
        if not pool:
            print(f"[{label}] no passing entry")
            continue
        pick = max(pool, key=lambda e: e["reply"][key])
        r = pick["reply"]
        print(f"[{label}] {pick['time']} tokens={r['tokens']}/{r['reference_tokens']} heartbeats={r['heartbeats']} proxy={r[key]}")
        print(pick["proof"])
        print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--theorem", required=True)
    s.add_argument("--run-dir", required=True)
    s.add_argument("--primary-only", action="store_true", help="refuse full checks from the agent")
    b = sub.add_parser("best")
    b.add_argument("--run-dir", required=True)
    args = parser.parse_args()
    serve(args) if args.action == "serve" else best(args)


if __name__ == "__main__":
    main()
