"""Seam B helpers: run the real budgeted runner and Pi against the scripted offline provider."""

from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from arena import lean_session, models
from arena.campaign import run_dir
from arena.engine import ROOT

NAME = "Core.InitsUpdatesComm"
FAKE = ROOT / "tests/fake_provider.ts"
CONFIG_ENTRY = """
import json, os
from arena import models
from arena.cli import main

def merge(into, changes):
    for key, value in changes.items():
        if isinstance(value, dict):
            merge(into[key], value)
        else:
            into[key] = value

merge(models.load(), json.loads(os.environ['ARENA_TEST_CONFIG']))
main()
"""
# The source Pi agent dir every fake run seeds from: an empty temp dir (no auth.json is needed offline).
AGENT_DIR = Path(tempfile.mkdtemp(prefix="arena-test-agent-"))
atexit.register(shutil.rmtree, AGENT_DIR, ignore_errors=True)
PI_AVAILABLE = shutil.which("pi") is not None and (ROOT / "workspaces/strata-v4.31.0").is_dir()


# Fake runs use this profile: neither of its models has a peak window, so the clock never matters to them.
PROFILE = "openrouter"
ORCHESTRATOR, WORKER = models.profile_models(PROFILE)
# The prices the scripted token counts in these tests were first written for (DeepSeek, $0.15 in / $0.60 out per M).
REFERENCE = models.load()["models"]["deepseek-v4.1-flash-or"]["price"]


def same_usd(tokens: int, kind: str = "output") -> int:
    """Tokens of `kind` on the profile's orchestrator that cost what `tokens` cost at the reference price."""
    return max(1, round(tokens * REFERENCE[kind] / models.load()["models"][ORCHESTRATOR]["price"][kind]))


def usd_output_tokens(usd: float) -> int:
    """Output tokens of the profile's orchestrator that cost `usd`."""
    return round(usd / models.load()["models"][ORCHESTRATOR]["price"]["output"] * 1e6)


class FakeRun:
    """One scripted run. `steps` are provider responses; see tests/fake_provider.ts."""

    def __init__(
        self,
        steps: list[dict],
        *extra: str,
        limit: str = "0.1",
        env: dict | None = None,
        run_id: str | None = None,
        timeout: int = 240,
        profile: str = PROFILE,
        session: bool = True,
        theorem: str = NAME,
        allow_internal_error: bool = False,
        compaction: dict | None = None,
        config: dict | None = None,
        agent_dir: Path | None = None,
    ):
        # Only a test that injects an internal error on purpose may opt out of the health guard (see health_problems).
        self.allow_internal_error = allow_internal_error
        self.run_id = run_id or f"test-{uuid.uuid4().hex[:10]}"
        self.directory = run_dir(self.run_id)
        self.work = Path(tempfile.mkdtemp())
        self.script = self.work / "script.json"
        self.script.write_text(json.dumps(steps))
        self.log = self.work / "requests.jsonl"
        # A test that needs other models.yaml values (early compaction, a short outage limit) deep-merges them into the
        # config in the child process.
        changes = {
            **(config or {}),
            **({} if compaction is None else {"models": {models.profile_models(profile)[0]: {"compaction": compaction}}}),
        }
        entry = ["-c", CONFIG_ENTRY] if changes else ["-m", "arena.cli"]
        self.command = [
            sys.executable,
            *entry,
            "run",
            "--profile",
            profile,
            "--theorem",
            theorem,
            "--run-id",
            self.run_id,
            "--limit-usd",
            limit,
            "--agent-dir",
            str(agent_dir or AGENT_DIR),
            "--test-extension",
            str(FAKE),
            *([] if session else ["--no-lean-session"]),
            *extra,
        ]
        # Pi wants a key for the registered openrouter-pin provider at startup; the fake never sends it anywhere.
        self.env = {
            **os.environ,
            "OPENROUTER_API_KEY": "offline-test",
            "ARENA_FAKE_SCRIPT": str(self.script),
            "ARENA_FAKE_LOG": str(self.log),
            **({"ARENA_TEST_CONFIG": json.dumps(changes)} if changes else {}),
            **(env or {}),
        }
        # A session run gets a Lean service of its own, stopped by cleanup(): the shared one would linger after
        # the test, and stopping that one could kill a live run's Lean.
        self.service: Path | None = None
        if session and lean_session.SERVICE_DIR_ENV not in (env or {}):
            self.service = self.work / "lean"
            self.env[lean_session.SERVICE_DIR_ENV] = str(self.service)
        # Machine-wide worker tokens would make the session depend on other runs' workers and on the memory free now.
        self.env.setdefault("ARENA_LEAN_TOKEN_DIR", str(self.work / "tokens"))
        self.env.setdefault("ARENA_MACHINE_MAX_WORKERS", "6")
        self.timeout = timeout
        self.result: subprocess.CompletedProcess | None = None

    def run(self, *extra: str, guard: bool = True) -> FakeRun:
        """Run to completion. The health guard fails the test at once on an internal tool error;
        `guard=False` leaves the check to the caller (call `health_problems` yourself)."""
        self.result = subprocess.run(
            [*self.command, *extra], cwd=ROOT, env=self.env, text=True, capture_output=True, timeout=self.timeout
        )
        if guard:
            self._assert_healthy()
        return self

    def health_problems(self) -> list[str]:
        """What no fake session may leave behind: an `internal_error` in any tool result, or a tool-errors.log."""
        if self.allow_internal_error or not self.directory.exists():
            return []
        problems = []
        log = self.directory / "tool-errors.log"
        if log.exists():
            problems.append(f"tool-errors.log exists:\n{log.read_text()[-2000:]}")
        for row in self.jsonl("trace-journal.jsonl"):
            if row.get("kind") == "tool_result" and "internal_error" in json.dumps(row, ensure_ascii=False):
                text = row.get("delivered_text") or row.get("text") or ""
                problems.append(f"{row.get('name')} tool_result has internal_error: {str(text)[:600]}")
        return problems

    def _assert_healthy(self) -> None:
        problems = self.health_problems()
        if problems:
            self.cleanup()  # the test fails here; leave no run directory or Lean service behind
            raise AssertionError("fake session health guard:\n" + "\n".join(problems))

    def start(self, *extra: str, own_group: bool = False) -> subprocess.Popen:
        """Launch without waiting, for tests that signal the runner.

        `own_group` puts the runner in a fresh process group, like a terminal
        foreground job, so a test can deliver Ctrl+C to the whole group.
        """
        self.process = subprocess.Popen(
            [*self.command, *extra],
            cwd=ROOT,
            env=self.env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=own_group,
        )
        return self.process

    def wait_for_requests(self, count: int, timeout: float = 60.0) -> bool:
        import time

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self.requests) >= count:
                return True
            time.sleep(0.2)
        return False

    def cleanup(self) -> None:
        # A run launched with start() never passed run()'s guard: check it now, raise only after cleaning up.
        problems = self.health_problems() if self.result is None and hasattr(self, "process") else []
        self.allow_internal_error = True  # checked once; a repeated cleanup only cleans
        if self.service is not None and self.service.exists():
            lean_session.stop_service(self.service)
        shutil.rmtree(self.directory, ignore_errors=True)
        shutil.rmtree(self.work, ignore_errors=True)
        if problems:
            raise AssertionError("fake session health guard:\n" + "\n".join(problems))

    @property
    def requests(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines() if line]

    def json(self, name: str):
        return json.loads((self.directory / name).read_text())

    def jsonl(self, name: str) -> list[dict]:
        path = self.directory / name
        rows = [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []
        if name == "trace-journal.jsonl":  # the extension stores payloads as deltas
            from arena.traces import expand_journal

            return expand_journal(rows)
        return rows

    @property
    def stdout(self) -> str:
        return self.result.stdout if self.result else ""


def message_text(message: dict) -> str:
    """Plain text of a transcript message: content blocks plus any system sections."""
    content = message.get("content", "")
    if isinstance(content, list):
        content = "\n".join(
            block.get("text") or json.dumps(block, ensure_ascii=False) for block in content if isinstance(block, dict)
        )
    sections = message.get("sections") or {}
    return "\n".join([str(content)] + [str(value) for value in sections.values()])


class AnthropicWire:
    """A local Anthropic Messages endpoint for Pi's real client.

    It enforces the request rules the real API rejects with HTTP 400 (the class of bug that
    stopped the first v5 run), records every payload, and streams scripted replies:
    each reply is {"text": str} or {"tool": name, "input": dict}. After the script it says "done".
    """

    def __init__(self, replies: list[dict], fail_first: int = 0):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        self.replies = list(replies)
        self.fail_first = fail_first
        self.payloads: list[dict] = []
        self.raw_bodies: list[bytes] = []
        self.rejections: list[str] = []
        wire = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                pass

            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                wire.raw_bodies.append(raw)
                body = json.loads(raw)
                wire.payloads.append(body)
                if wire.fail_first:
                    wire.fail_first -= 1
                    data = json.dumps(
                        {"type": "error", "error": {"type": "api_error", "message": "internal server error 500"}}
                    )
                    self.send_response(500)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data.encode())
                    return
                problem = wire.invalid(body)
                if problem:
                    wire.rejections.append(problem)
                    data = json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": problem}})
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(data.encode())
                    return
                reply = wire.replies.pop(0) if wire.replies else {"text": "done"}
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for event in wire.events(body, reply):
                    self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @staticmethod
    def invalid(body: dict) -> str | None:
        limit = body.get("max_tokens")
        if not isinstance(limit, int) or limit < 1:
            return "max_tokens: field required"
        thinking = body.get("thinking") or {}
        if thinking.get("type") == "enabled":
            budget = thinking.get("budget_tokens")
            if not isinstance(budget, int) or budget < 1024:
                return "thinking.budget_tokens: must be at least 1024"
            if budget >= limit:
                return "`max_tokens` must be greater than `thinking.budget_tokens`"
        for tool in body.get("tools") or []:
            schema = tool.get("input_schema") or {}
            if schema.get("type") != "object" or {"anyOf", "oneOf", "allOf"} & set(schema):
                return f"tools.{tool.get('name')}.input_schema: must be a top-level object schema"
        return None

    @staticmethod
    def events(body: dict, reply: dict) -> list[dict]:
        usage = {
            "input_tokens": 300,
            "output_tokens": 1,
            "cache_read_input_tokens": 4000,
            "cache_creation_input_tokens": 100,
        }
        usage.update(reply.get("usage") or {})
        events: list[dict[str, Any]] = [
            {
                "type": "message_start",
                "message": {
                    "id": "msg_offline",
                    "type": "message",
                    "role": "assistant",
                    "model": body.get("model"),
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": usage,
                },
            }
        ]
        index = 0
        if reply.get("redacted"):
            events += [
                {
                    "type": "content_block_start",
                    "index": index,
                    "content_block": {"type": "redacted_thinking", "data": reply["redacted"]},
                },
                {"type": "content_block_stop", "index": index},
            ]
            index += 1
        if "tool" in reply:
            events += [
                {
                    "type": "content_block_start",
                    "index": index,
                    "content_block": {
                        "type": "tool_use",
                        "id": f"toolu_{uuid.uuid4().hex[:12]}",
                        "name": reply["tool"],
                        "input": {},
                    },
                },
                {
                    "type": "content_block_delta",
                    "index": index,
                    "delta": {"type": "input_json_delta", "partial_json": json.dumps(reply["input"])},
                },
            ]
            stop = "tool_use"
        else:
            events += [
                {"type": "content_block_start", "index": index, "content_block": {"type": "text", "text": ""}},
                {"type": "content_block_delta", "index": index, "delta": {"type": "text_delta", "text": reply["text"]}},
            ]
            stop = "end_turn"
        return [
            *events,
            {"type": "content_block_stop", "index": index},
            {
                "type": "message_delta",
                "delta": {"stop_reason": stop, "stop_sequence": None},
                "usage": {"output_tokens": (reply.get("usage") or {}).get("output_tokens", 40)},
            },
            {"type": "message_stop"},
        ]

    def close(self) -> None:
        self.server.shutdown()
