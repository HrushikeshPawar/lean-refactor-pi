"""Persistent per-run Lean sessions.

Every probe, evaluation and profile used to run a fresh `lake env lean <file>`, which
re-imports the libraries and re-elaborates the unchanged file prefix on each call. A
session keeps Lean's own language server alive for the run. The candidate file is an
open document; a new draft is a `textDocument/didChange` that Lean re-elaborates
incrementally from the first changed line, so only the target theorem is elaborated.

Model tool calls are one-shot processes, so the servers are owned by one service per machine
(`python -m arena.lean_session serve`), started on demand by `ensure_service`. A run leases the
toolchains it uses; a toolchain closes when no lease or hold has named it for RELEASE_GRACE_S, so
the next run of the same row finds it warm. Compile paths reach the service through the Unix
socket named in `ARENA_LEAN_SESSION`. Anything that goes wrong (no service, crash, stale
fingerprint, no memory) is a not-ok reply, which the caller records as an inconclusive check; it never
falls back to a cold compile.

Messages are rendered exactly like the command line renders them, so the diagnostics
parser and every line number downstream are unchanged.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import signal
import socket
import socketserver
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager, nullcontext, suppress
from functools import lru_cache
from pathlib import Path
from typing import IO, cast

ROOT = Path(__file__).resolve().parents[1]
ENV = "ARENA_LEAN_SESSION"
PROTOCOL = 2
SOCKET_NAME = "service.sock"
INFO_NAME = "service.json"
LOG_NAME = "service.log"
LOCK_NAME = "start.lock"
SERVICE_DIR_ENV = "ARENA_LEAN_SERVICE_DIR"
RUN_ID_ENV = "ARENA_LEAN_RUN_ID"
SESSION_FILES = ("lean-session.sock", "lean-session.json", "lean-session")
PRIMARY_MIN_WORKERS = 2
WORKER_GB = 3.0  # planning figure until a real worker has been measured
RESERVE_GB = 5.0  # memory that must stay available after opening another worker


def workers_for(cpus: int, available_gb: float) -> int:
    """The worker rule on given readings: min(cpus - 1, (available GB - 5) / 3 workers), clamped to 2..10."""
    return max(2, min(cpus - 1, int((available_gb - RESERVE_GB) / WORKER_GB), 10))


def auto_workers() -> int:
    """Model workers the machine can carry: one fewer than the logical CPUs, and as many 3 GB workers as the
    available memory leaves room for after a 5 GB reserve (read when the daemon starts; the per-worker memory guard
    still applies), never fewer than 2 nor more than 10. One run cannot use more than about 10 concurrent compiles
    (Sol plus four helpers with 2-3 drafts each); the background worker per toolchain is extra."""
    cpus = os.cpu_count() or 2
    try:
        meminfo = {line.split(":", 1)[0]: int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()}
        available = meminfo["MemAvailable"] / 1024 / 1024
    except (OSError, ValueError, KeyError, IndexError):
        available = RESERVE_GB + 3 * WORKER_GB
    return workers_for(cpus, available)


def _workers_from_env(name: str) -> int:
    value = os.environ.get(name, "")
    return int(value) if value.isdigit() and int(value) > 0 else auto_workers()


PRIMARY_MAX_WORKERS = _workers_from_env("ARENA_RUN_LEAN_WORKERS")  # model workers per run; the daemon reads it at start
OTHER_WORKERS = 1  # background workers per run (work with no run shares one)
TRY_MAX_SNIPPETS = 8
BACKGROUND_TOKENS = (
    64  # token files kept past the machine limit for the background workers (one per live run and toolchain)
)
MODEL_QUEUE_TIMEOUT = 900.0  # a model request may wait this long for a free worker; not charged to its check timeout
QUEUE_LOG_S = 30  # waits for a worker longer than this are logged
SALVAGE_WAIT = 60.0  # a "salvage" request waits this long for a worker and the loading gate, then is refused as busy
OPEN_TIMEOUT = 900  # a fresh worker's header (imports) may take this long; not charged to a request's timeout
MACHINE_MAX_WORKERS = _workers_from_env("ARENA_MACHINE_MAX_WORKERS")  # model workers across every daemon on the machine (background workers are extra)
TOKEN_DIR_NAME = "arena-lean-workers"
OPENING_NAME = (
    "opening.lock"  # held by whichever worker on the machine is loading its imports (see WorkerBudget.opening)
)
PRESSURE_LIMIT = 20.0  # memory-pressure "some avg10" (%) above which the machine counts as full; oomd kills the slice at 50% for 20 s
ADHOC_IDLE_S = 600  # a project no lease or hold ever named closes after this long without a request
RELEASE_GRACE_S = 120.0  # a project stays warm this long after its last lease or hold ends, for the row's next run
SERVICE_LINGER_S = 600  # the service exits after this long with no projects, leases or holds
SOCKET_LIMIT = 100  # sun_path is 108 bytes
# The server asks `lake setup-file` for the file's options and imports. Those options (a lakefile's
# `leanOptions`, such as warnings as errors) are not what `lake env lean <file>` compiles with, so
# the session must not receive them: `lake env` supplies LEAN_PATH, and pointing LAKE at nothing
# makes the server treat the file as having no lakefile.
NO_LAKE = "/nonexistent/arena-no-lake"
PSS_LOG_S = 60
PSS_LOG_MAX_BYTES = 5 * 1024 * 1024


def service_dir() -> Path:
    """Return the machine-wide service directory."""
    if value := os.environ.get(SERVICE_DIR_ENV):
        return Path(value)
    if value := os.environ.get("XDG_RUNTIME_DIR"):
        return Path(value) / "arena-lean-service"
    return Path("/tmp") / f"arena-lean-service-{os.getuid()}"


def reorder_lean_path(lean_path: str, project: Path) -> str:
    """Put the project's own build folder first. `lake env` lists every dependency before it, so each of the
    thousands of project modules is first looked up (and missed) in all of them: on a FUSE drive that is 128 s
    against 35 s. Order of the others is kept; duplicates are dropped."""
    own = str(project / ".lake" / "build" / "lib" / "lean")
    parts = [part for part in lean_path.split(os.pathsep) if part]
    first = [part for part in parts if os.path.normpath(part) == os.path.normpath(own)][:1]
    seen = set(first)
    rest = []
    for part in parts:
        if part not in seen and not (first and os.path.normpath(part) == os.path.normpath(own)):
            seen.add(part)
            rest.append(part)
    return os.pathsep.join(first + rest)


@lru_cache(maxsize=16)
def server_lean_path(project: str) -> str | None:
    """The reordered LEAN_PATH the language server should run with (computed once per project), or None when
    `lake env printenv LEAN_PATH` fails: the server then runs with lake's own order."""
    try:
        done = subprocess.run(
            ["lake", "env", "printenv", "LEAN_PATH"], cwd=project, capture_output=True, text=True, timeout=120
        )
        value = done.stdout.strip()
        if done.returncode != 0 or not value:
            return None
        return reorder_lean_path(value, Path(project))
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _log(message: str) -> None:
    """One timestamped line on stderr, captured in service.log as the record of why
    a probe went cold (worker refused, evicted, timed out) once the run is over."""
    with suppress(OSError, ValueError):
        print(f"{time.strftime('%H:%M:%S')} {message}", file=sys.stderr, flush=True)


# -- machine-wide worker budget ---------------------------------------------------------------


class _Token:
    """A held flock on one token file. Closing the file (or the process dying) frees it."""

    def __init__(self, fd: int, name: str):
        self.fd, self.name = fd, name

    def release(self) -> None:
        fd, self.fd = self.fd, -1
        if fd >= 0:
            with suppress(OSError):
                os.close(fd)  # closing the descriptor drops the flock

    def __del__(self) -> None:
        self.release()


class WorkerBudget:
    """At most `limit` Lean workers across every session daemon on the machine.

    One token file per worker, each held with `flock` for as long as the worker exists. The kernel drops
    the lock when the holder exits, so a crashed daemon frees its tokens by itself."""

    def __init__(self, directory: Path | None = None, limit: int | None = None):
        if directory is None:
            env = os.environ.get("ARENA_LEAN_TOKEN_DIR")
            directory = Path(env) if env else Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / TOKEN_DIR_NAME
        self.directory = directory
        self.limit = MACHINE_MAX_WORKERS if limit is None else limit

    def acquire(self, background: bool = False) -> _Token | None:
        """A token, or None when every one is held. An unusable directory enforces nothing (a no-op token).
        Background workers draw from a reserved range past `limit`, so a session's guaranteed background worker
        is never crowded out by model workers."""
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
        except OSError:
            return _Token(-1, "unshared")
        numbers = range(self.limit, self.limit + BACKGROUND_TOKENS) if background else range(self.limit)
        for number in numbers:
            path = self.directory / f"worker-{number}.lock"
            try:
                fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o666)
            except OSError:
                return _Token(-1, "unshared")
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                os.close(fd)
                continue
            return _Token(fd, path.name)
        return None

    def available(self, background: bool = False) -> bool:
        token = self.acquire(background)
        if token is None:
            return False
        token.release()
        return True

    @contextmanager
    def opening(self, need_gb: float, timeout: float) -> Generator[float]:
        """Hold the machine-wide right to load one worker's imports, once `need_gb` fits above RESERVE_GB; yields the
        seconds spent waiting. A worker still loading has not reached its size, so memory read at open time cannot be
        trusted while another one loads: three runs warming at once each saw 24 GB free and filled swap together."""
        deadline = time.monotonic() + timeout
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.directory / OPENING_NAME, os.O_RDWR | os.O_CREAT, 0o666)
        except OSError:
            fd = -1  # an unusable directory gates nothing but memory
        try:
            while fd >= 0:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        _log(f"loading gate refused: another Lean worker was still loading after {timeout:.0f} s")
                        raise SessionError(f"another Lean worker was still loading after {timeout:.0f} s") from None
                    time.sleep(0.2)
            while (free := _available_gb()) is not None and (free - need_gb < RESERVE_GB or _under_pressure()):
                if time.monotonic() >= deadline:
                    _log(f"loading gate refused after {timeout:.0f} s: {free:.1f} GB available, memory pressure {_memory_pressure()}")
                    raise SessionError(f"no memory to load a Lean worker ({free:.1f} GB available)")
                time.sleep(1.0)
            yield timeout - (deadline - time.monotonic())
        finally:
            if fd >= 0:
                os.close(fd)  # drops the flock


# -- fingerprint ------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def code_sha() -> str:
    """Hash of the code that decides what text is compiled and how it is read back, as this
    process loaded it: a daemon started before an edit and a client started after it disagree."""
    digest = hashlib.sha256()
    for name in ("engine.py", "lean_session.py"):
        digest.update((Path(__file__).with_name(name)).read_bytes())
    return digest.hexdigest()[:16]


def fingerprint(project: Path) -> dict:
    """What a session's elaborated state depends on besides the file text."""

    def read(name: str) -> str:
        try:
            return (project / name).read_text()
        except OSError:
            return ""

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=project, text=True, capture_output=True).stdout.strip()
    return {
        "toolchain": read("lean-toolchain").strip(),
        "pin": head,
        "manifest": hashlib.sha256(read("lake-manifest.json").encode()).hexdigest()[:16],
        "code": code_sha(),
    }


# -- rendering ---------------------------------------------------------------------------------


def _codepoint_column(line: str, utf16: int) -> int:
    seen = columns = 0
    for char in line:
        if seen >= utf16:
            break
        seen += 2 if ord(char) > 0xFFFF else 1
        columns += 1
    return columns


def render(diagnostics: list[dict], text: str, display: str) -> tuple[int, str]:
    """Language-server diagnostics -> (exit code, text) as `lean <file>` prints them.

    The command line prints an information message as bare text and warnings and errors
    as `file:line:column: severity: text` with a 1-based line and a code-point column.
    """
    lines = text.split("\n")
    out: list[str] = []
    failed = False
    for item in diagnostics:
        severity = item.get("severity", 1)
        message = item["message"]
        if severity in (1, 2):
            start = item["range"]["start"]
            line = lines[start["line"]] if start["line"] < len(lines) else ""
            label = "error" if severity == 1 else "warning"
            message = f"{display}:{start['line'] + 1}:{_codepoint_column(line, start['character'])}: {label}: {message}"
            failed = failed or severity == 1
        if not message or not message.endswith("\n"):
            message += "\n"
        out.append(message)
    return (1 if failed else 0), "".join(out).strip()


# -- language-server client --------------------------------------------------------------------


class SessionError(RuntimeError):
    """The session cannot answer; the caller records an inconclusive check."""


class _Doc:
    def __init__(self, uri: str):
        self.uri = uri
        self.version = 0
        self.text: str | None = None
        self.result: dict | None = None
        self.diagnostics: dict | None = None
        self.progress_line: int | None = None
        self.lock = threading.Lock()
        self.busy = False
        self.used = time.monotonic()
        self.lane = "model"
        self.request_class = "opportunistic"
        self.queue_reason: str | None = None
        self.header_wait = 0.0  # seconds its last header load waited for the machine-wide opening lock
        self.header: str | None = None  # the text of the imports and prefix this document was opened with
        self.run: str | None = None  # the run whose request last held this document (kept after release)
        self.display: str | None = None
        self.stale = False  # its file prefix changed while it was busy: closed when released
        self.opening = False  # a warm is loading its header; other runs' warms wait for it
        self.token: _Token | None = None


class LeanServer:
    """One `lake env lean --server` for one pinned project, with one worker per open document."""

    def __init__(self, project: Path, log: Path):
        self.project = project
        self.log = log
        self.process: subprocess.Popen | None = None
        self.pending: dict[int, dict] = {}
        self.docs: dict[str, _Doc] = {}
        self.next_id = 1
        self.write_lock = threading.Lock()
        self.state_lock = threading.Lock()
        self.dead: str | None = None
        self.started = 0.0
        self.open_gate: Callable[[float], AbstractContextManager[float]] | None = None

    # lifecycle
    def command(self) -> list[str]:
        path = server_lean_path(str(self.project))
        override = [f"LEAN_PATH={path}"] if path else []  # env's later assignment overrides lake's order
        return ["lake", "env", "env", f"LAKE={NO_LAKE}", *override, "lean", "--server"]

    def start(self, timeout: float = 120) -> None:
        self.log.parent.mkdir(parents=True, exist_ok=True)
        errors = self.log.open("ab")
        self.process = subprocess.Popen(
            self.command(),
            cwd=self.project,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
            start_new_session=True,
        )
        errors.close()
        threading.Thread(target=self._read, daemon=True, name="lean-reader").start()
        reply = self._request(
            "initialize",
            {
                "processId": os.getpid(),
                "rootUri": self.project.as_uri(),
                "capabilities": {"textDocument": {}},
                "initializationOptions": {},
            },
            timeout,
        )
        if "error" in reply:
            raise SessionError(f"Lean server rejected initialize: {reply['error']}")
        self._send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
        self.started = time.monotonic()

    @property
    def pgid(self) -> int | None:
        return self.process.pid if self.process is not None else None

    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None and self.dead is None

    def stop(self) -> None:
        process, self.process = self.process, None
        self.dead = self.dead or "stopped"
        self._wake_all()
        if process is None:
            return
        tree = process_tree(process.pid)
        with suppress(OSError):
            if process.stdin is not None:
                process.stdin.close()
        for number in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(process.pid, number)
            except (ProcessLookupError, PermissionError):
                break
            try:
                process.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                continue
        for pid in tree + process_tree(process.pid):  # workers have groups of their own
            with suppress(ProcessLookupError, PermissionError):
                os.kill(pid, signal.SIGKILL)

    # wire
    def _send(self, message: dict) -> None:
        data = json.dumps(message).encode()
        process = self.process
        if process is None or process.stdin is None:
            raise SessionError("Lean server is not running")
        try:
            with self.write_lock:
                process.stdin.write(b"Content-Length: %d\r\n\r\n" % len(data) + data)
                process.stdin.flush()
        except (OSError, ValueError) as error:
            raise SessionError(f"Lean server connection lost: {error}") from None

    def _request(self, method: str, params: dict, timeout: float) -> dict:
        with self.state_lock:
            if self.dead:
                raise SessionError(f"Lean server is {self.dead}")
            number = self.next_id
            self.next_id += 1
            waiter: dict[str, object] = {"event": threading.Event(), "reply": None}
            self.pending[number] = waiter
        self._send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        event = waiter["event"]
        if not event.wait(timeout):
            self.pending.pop(number, None)
            raise TimeoutError(method)
        reply = waiter["reply"]
        if not isinstance(reply, dict):
            raise SessionError(f"Lean server is {self.dead or 'gone'}")
        return reply

    def _wake_all(self) -> None:
        for waiter in list(self.pending.values()):
            waiter["event"].set()

    def _read(self) -> None:
        process = self.process
        stream = process.stdout if process else None
        try:
            while stream is not None:
                length = None
                while True:
                    header = stream.readline()
                    if not header:
                        raise EOFError
                    header = header.strip()
                    if not header:
                        break
                    if header.lower().startswith(b"content-length:"):
                        length = int(header.split(b":")[1])
                if length is None:
                    continue
                self._dispatch(json.loads(stream.read(length)))
        except (EOFError, OSError, ValueError):
            pass
        finally:
            self.dead = self.dead or "crashed"
            self._wake_all()
            if process is not None:
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=10)  # reap it so a crashed server is not left as a zombie

    def _dispatch(self, message: dict) -> None:
        method = message.get("method")
        if method is not None and "id" in message:
            # The server asks the client to refresh editor state; acknowledge so it stops asking.
            with suppress(SessionError):
                self._send({"jsonrpc": "2.0", "id": message["id"], "result": None})
        elif method == "textDocument/publishDiagnostics":
            params = message["params"]
            doc = self.docs.get(params["uri"])
            if doc is not None:
                doc.diagnostics = params
        elif method == "$/lean/fileProgress":
            params = message.get("params", {})
            doc = self.docs.get(params.get("textDocument", {}).get("uri"))
            if doc is not None:
                lines = [item.get("range", {}).get("start", {}).get("line") for item in params.get("processing", [])]
                lines = [line for line in lines if isinstance(line, int)]
                if lines:
                    doc.progress_line = max(lines) if doc.progress_line is None else max(doc.progress_line, *lines)
        elif method is None and "id" in message:
            waiter = self.pending.pop(message["id"], None)
            if waiter is not None:
                waiter["reply"] = message
                waiter["event"].set()

    # documents
    def doc(self, uri: str) -> _Doc:
        with self.state_lock:
            return self.docs.setdefault(uri, _Doc(uri))

    def _send_text(self, doc: _Doc, text: str) -> int:
        """Open or change the document to `text` under a fresh version; returns that version."""
        doc.version += 1
        version = doc.version
        doc.diagnostics = None
        doc.progress_line = None
        if doc.text is None:
            self._send(
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didOpen",
                    "params": {
                        "textDocument": {"uri": doc.uri, "languageId": "lean4", "version": version, "text": text}
                    },
                }
            )
        else:
            self._send(
                {
                    "jsonrpc": "2.0",
                    "method": "textDocument/didChange",
                    "params": {
                        "textDocument": {"uri": doc.uri, "version": version},
                        "contentChanges": [{"text": text}],
                    },
                }
            )
        doc.text = text
        doc.result = None
        return version

    def open_header(
        self, doc: _Doc, header: str, timeout: float = OPEN_TIMEOUT, gate_timeout: float | None = None
    ) -> float:
        """Load only the header (imports and the pinned prefix) into `doc` and wait for it; returns the seconds
        that took. On any failure the document is closed and SessionError raised: the worker is not usable."""
        with self.open_gate(timeout if gate_timeout is None else gate_timeout) if self.open_gate else nullcontext(0.0) as waited:
            started = time.monotonic()  # the load itself; the machine-wide opening lock wait is `doc.header_wait`
            doc.header_wait = round(waited, 3)
            left = max(1.0, timeout - waited)
            version = self._send_text(doc, header)
            doc.header = header
            try:
                reply = self._request("textDocument/waitForDiagnostics", {"uri": doc.uri, "version": version}, left)
            except TimeoutError:
                self.close_doc(doc)
                raise SessionError(f"the file header did not load within {timeout:.0f} s") from None
            except SessionError:
                self.close_doc(doc)
                raise
        if "error" in reply:
            self.close_doc(doc)
            raise SessionError(f"waitForDiagnostics failed: {reply['error'].get('message', reply['error'])[:200]}")
        return round(time.monotonic() - started, 3)

    def check(
        self,
        doc: _Doc,
        text: str,
        timeout: float,
        header_end: int | None = None,
        open_timeout: float = OPEN_TIMEOUT,
        run_id: str | None = None,
        gate_timeout: float | None = None,
    ) -> dict:
        """Make `doc` hold `text`; return its diagnostics once Lean has elaborated all of it.

        The caller holds the document exclusively. With `header_end`, a fresh document is first opened with
        only `text[:header_end]` (waited for up to `open_timeout`, which is not charged to `timeout`), so the
        imports are loaded before the request's clock starts. A timeout does not close a document whose
        header is known: it is changed back to the header, which cancels the proof's elaboration and keeps
        the imports loaded (`warm_kept`). Anything else closes the document, which ends its worker.
        """
        header = text[:header_end] if header_end else None
        if header is not None and doc.text is not None and doc.header is not None and doc.header != header:
            self.close_doc(doc)  # the file above the target changed: nothing loaded can be reused
        if text == doc.text and doc.result is not None:
            return {
                **{k: v for k, v in doc.result.items() if k not in ("header_seconds", "header_wait_seconds")},
                "unchanged": True,
            }
        before = doc.text
        header_seconds = None
        if doc.text is None and header is not None:
            header_seconds = self.open_header(doc, header, open_timeout, gate_timeout)
            before = None  # to the caller this is a fresh worker
            _log(f"header open run={run_id or 'ad-hoc'} {Path(doc.uri).name}: {header_seconds:.1f} s")
        started = time.monotonic()
        version = self._send_text(doc, text)
        try:
            reply = self._request("textDocument/waitForDiagnostics", {"uri": doc.uri, "version": version}, timeout)
        except TimeoutError:
            partial = doc.diagnostics
            timed_out = {
                "timeout": True,
                "partial": partial.get("diagnostics", []) if partial and partial.get("version") == version else [],
                "progress_line": doc.progress_line,
            }
            if header_seconds is not None:
                timed_out["header_seconds"] = header_seconds
                timed_out["header_wait_seconds"] = doc.header_wait
            if header is not None and doc.header == header:
                try:  # a newer version cancels the elaboration of the old one; the imports stay loaded
                    self._send_text(doc, header)
                    timed_out["warm_kept"] = True
                    _log(f"timeout kept {Path(doc.uri).name} warm after {timeout:.1f} s")
                    return timed_out
                except SessionError:
                    pass
            self.close_doc(doc)
            return timed_out
        if "error" in reply:
            self.close_doc(doc)
            raise SessionError(f"waitForDiagnostics failed: {reply['error'].get('message', reply['error'])[:200]}")
        deadline = time.monotonic() + 10
        while (doc.diagnostics is None or doc.diagnostics.get("version") != version) and time.monotonic() < deadline:
            if self.dead:
                raise SessionError(f"Lean server is {self.dead}")
            time.sleep(0.01)
        published = doc.diagnostics
        if published is None or published.get("version") != version:
            self.close_doc(doc)
            raise SessionError("Lean server published no diagnostics for the new text")
        result = {
            "diagnostics": published["diagnostics"],
            "seconds": round(time.monotonic() - started, 3),
            "changed_from_line": _first_difference(before, text),
        }
        if header_seconds is not None:
            result["header_seconds"] = header_seconds
            result["header_wait_seconds"] = doc.header_wait
        if header is not None:
            doc.header = header
        doc.result = result
        return result

    def close_doc(self, doc: _Doc) -> None:
        if doc.text is not None:
            with suppress(SessionError):
                self._send(
                    {"jsonrpc": "2.0", "method": "textDocument/didClose", "params": {"textDocument": {"uri": doc.uri}}}
                )
        doc.text = None
        doc.result = None
        doc.header = None
        doc.version += 1  # a reopened document must not reuse a version the server has seen


def _first_difference(before: str | None, after: str) -> int | None:
    """1-based line where `after` first differs from `before`; None when there was no earlier text."""
    if before is None:
        return None
    limit = min(len(before), len(after))
    at = next((i for i in range(limit) if before[i] != after[i]), limit)
    return after.count("\n", 0, at) + 1


def _utf16_column(line_text: str, column: int) -> int:
    return len(line_text[:column].encode("utf-16-le")) // 2


def _position(text: str, line: int, column: int) -> dict:
    lines = text.splitlines()
    source = lines[line] if 0 <= line < len(lines) else ""
    return {"line": line, "character": _utf16_column(source, column)}


def _replace_hole(text: str, hole: dict, snippet: str) -> str:
    lines = text.splitlines(keepends=True)
    start, end = hole["line"], hole["end_line"]
    before = "".join(lines[:start]) + lines[start][: hole["column"]]
    after = lines[end][hole["end_column"] :]
    return before + snippet + after


# -- daemon --------------------------------------------------------------------------------------


def _available_gb() -> float | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1024 / 1024
    except (OSError, ValueError):
        pass
    return None


def _memory_pressure() -> float | None:
    """The kernel's "some avg10" memory stall percentage; mmapped .olean pages count as available yet thrash."""
    try:
        for line in Path("/proc/pressure/memory").read_text().splitlines():
            if line.startswith("some "):
                return float(dict(f.split("=") for f in line.split()[1:])["avg10"])
    except (OSError, ValueError, KeyError):
        pass
    return None


def _under_pressure() -> bool:
    pressure = _memory_pressure()
    return pressure is not None and pressure > PRESSURE_LIMIT


def process_tree(root: int | None) -> list[int]:
    """`root` and every process below it. The server starts each worker in a process group of its own,
    so a group is not enough to find them."""
    if root is None:
        return []
    children: dict[int, list[int]] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            parent = int((entry / "stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        children.setdefault(parent, []).append(int(entry.name))
    found, queue = [], [root]
    while queue:
        pid = queue.pop()
        if pid in found:
            continue
        found.append(pid)
        queue.extend(children.get(pid, []))
    return [pid for pid in found if Path(f"/proc/{pid}").exists()]


def pid_pss_gb(pid: int) -> float | None:
    """Proportional memory of one process, or None when its smaps data is unavailable."""
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1]) / 1024 / 1024
    except (OSError, ValueError):
        return None
    return None


def tree_pss_gb(root: int | None, pss_reader: Callable[[int], float | None] = pid_pss_gb) -> float:
    """Proportional memory of a process tree (the server and its workers)."""
    return sum(value for pid in process_tree(root) if (value := pss_reader(pid)) is not None)


def worker_pss(root_pid: int | None) -> dict[int, float]:
    """PSS in GB for each Lean worker below a server process."""
    result = {}
    for pid in process_tree(root_pid):
        try:
            command = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        if "lean" in command and "--worker" in command:
            value = pid_pss_gb(pid)
            if value is not None:
                result[pid] = value
    return result


def worker_document(pid: int) -> str | None:
    """The document URI a `lean --worker` process serves: Lean passes it as the worker's last argument."""
    try:
        words = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
    except OSError:
        return None
    words = [word for word in words if word]
    return words[-1] if "--worker" in words[:-1] else None


def external_lean_pss(own_pids: set[int]) -> dict[int, float]:
    """PSS for Lean processes not owned by this service."""
    result = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) in own_pids:
            continue
        try:
            command = (entry / "comm").read_text().strip()
        except OSError:
            continue
        if command == "lean":
            value = pid_pss_gb(int(entry.name))
            if value is not None:
                result[int(entry.name)] = value
    return result


def _mem_snapshot() -> tuple[float | None, float | None]:
    available = _available_gb()
    swap = None
    try:
        values = {
            line.split(":", 1)[0]: int(line.split()[1])
            for line in Path("/proc/meminfo").read_text().splitlines()
            if line.startswith(("SwapTotal:", "SwapFree:"))
        }
        if "SwapTotal" in values and "SwapFree" in values:
            swap = (values["SwapTotal"] - values["SwapFree"]) / 1024 / 1024
    except (OSError, ValueError, IndexError):
        pass
    return available, swap


def _admission_reply(error: SessionError) -> dict:
    """Memory and worker refusals are infrastructure outcomes, not proof failures."""
    reason = str(error)
    reply = {"ok": False, "stale": reason.startswith("stale"), "reason": reason}
    if reason.startswith("stale") or reason == "session closing":
        return reply
    if reason == "Lean server crashed":
        reply.update(outcome="inconclusive", cause="worker", admission="denied")
        return reply
    memory = "memory" in reason
    queued = reason.startswith("queued") or reason.endswith("busy for too long")
    reply.update(
        outcome="inconclusive",
        cause="resource" if memory else "worker",
        admission="queued" if queued else "denied",
    )
    return reply


def _denied(reason: str, cause: str = "worker") -> dict:
    return {"ok": False, "reason": reason, "outcome": "inconclusive", "cause": cause, "admission": "denied"}


def running(pid: int) -> bool:
    """Alive and not a zombie."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return False


REQUEST_CLASSES = ("sol_foreground", "full_check", "ds_experiment", "opportunistic", "salvage")
DS_LEAN_LIMIT = max(1, PRIMARY_MAX_WORKERS - 1)  # DeepSeek compilations at once per run: one model slot stays free for Sol and full checks


class _Waiter:
    """One queued Lean admission. Priority is the request class, then arrival order."""

    def __init__(self, seq: int, request_class: str, lane: str, header: str | None, run: str | None = None):
        self.seq = seq
        self.run = run
        self.request_class = request_class
        self.lane = lane
        self.header = header
        self.queue_reason: str | None = None


def normalize_request_class(value: object) -> str:
    """Lane labels do not assign priority. An omitted or unknown class is the lowest one."""
    if isinstance(value, str) and value in REQUEST_CLASSES:
        return value
    return "opportunistic"


def select_waiter(
    waiters: list[_Waiter],
    *,
    ds_compiling: dict[str | None, int],
    lane: str,
    capped_runs: frozenset = frozenset(),
    held: dict[str | None, int] | None = None,
) -> _Waiter | None:
    """A run holding fewer than its share (`PRIMARY_MIN_WORKERS`) of model workers first, then the highest priority
    class, then FIFO: a starting run is never starved by classes another run keeps winning. A run's second DeepSeek
    compilation waits while one of its own executes; a run at its lane cap does not hold up another run's request."""
    eligible = [
        waiter
        for waiter in waiters
        if waiter.lane == lane and waiter.run not in capped_runs and not (waiter.request_class == "ds_experiment" and ds_compiling.get(waiter.run, 0) >= DS_LEAN_LIMIT)
    ]
    if not eligible:
        return None
    fair, counts = lane == "model" and held is not None, held or {}
    return min(
        eligible,
        key=lambda waiter: (
            fair and counts.get(waiter.run, 0) >= PRIMARY_MIN_WORKERS,
            REQUEST_CLASSES.index(waiter.request_class),
            waiter.seq,
        ),
    )


class _Entry:
    """A toolchain's server and its document slots."""

    def __init__(self, project: Path, key: dict, server: LeanServer):
        self.project = project
        self.key = key
        self.server = server
        self.slots: list[_Doc] = []
        self.condition = threading.Condition()
        self.used = time.monotonic()
        self.worker_gb = WORKER_GB
        self.worker_gb_source = "fallback"
        self.worker_gb_samples = 0
        self.prefixes: dict[tuple[str | None, str], str] = {}  # (run, file) -> hash of the text before the target
        self.unreferenced_since: float | None = None  # when the last lease or hold naming it ended
        self.was_referenced = False
        self.waiters: list[_Waiter] = []
        self.next_waiter = 0

    def lane_slots(self, lane: str) -> list[_Doc]:
        return [slot for slot in self.slots if slot.lane == lane]


class Session:
    def __init__(
        self,
        directory: Path,
        budget: WorkerBudget | None = None,
        *,
        mem_fn=None,
        pss_fn=None,
        external_fn=None,
        document_fn=None,
    ):
        self.directory = directory
        self.budget = budget if budget is not None else WorkerBudget()
        self._reserved: _Token | None = None  # a token _may_open took for the slot its caller is about to create
        self.logs = directory / "lean-session"
        self.leases: dict[str, dict] = {}
        self.holds: dict[str, dict] = {}
        self.entries: dict[str, _Entry] = {}
        self._starting: dict[str, threading.Lock] = {}  # one server start per project at a time
        self.lock = threading.Lock()
        self.counter = 0
        self.closing = False
        self.last_active = time.monotonic()
        self.mem_fn = mem_fn or _mem_snapshot
        self.pss_fn = pss_fn or worker_pss
        self.external_fn = external_fn or external_lean_pss
        self.document_fn = document_fn or worker_document
        self.last_pss_log = time.monotonic()

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        return running(pid)

    @staticmethod
    def _name(project: Path | str) -> str:
        return str(Path(project).resolve())

    def _referenced_locked(self, name: str) -> bool:
        return any(name == lease["primary"] or name in lease.get("others", []) for lease in self.leases.values()) or any(
            name in hold["projects"] for hold in self.holds.values()
        )

    def _is_adhoc(self, entry: _Entry) -> bool:
        return not entry.was_referenced

    def _claim(self, names: list[str]) -> None:
        """A new lease or hold stops its projects' grace countdown; they are never ad hoc again. Caller holds the lock."""
        for name in names:
            if entry := self.entries.get(name):
                entry.was_referenced = True
                entry.unreferenced_since = None

    def _unclaim(self, names: list[str]) -> list[str]:
        """Start the grace countdown of every open project nothing references any more. Caller holds the lock."""
        now, closing = time.monotonic(), []
        for name in names:
            entry = self.entries.get(name)
            if entry is not None and not self._referenced_locked(name):
                if entry.unreferenced_since is None:
                    entry.unreferenced_since = now
                closing.append(name)
        return closing

    def lease(self, request: dict) -> dict:
        pid = int(request.get("pid", 0))
        run_id = str(request.get("run_id", ""))
        if not run_id or not self._pid_alive(pid):
            return {"ok": False, "reason": "lease pid is not alive"}
        primary = self._name(request["primary"])
        others = [self._name(project) for project in request.get("others", [])]
        with self.lock:
            self.leases[run_id] = {"pid": pid, "primary": primary, **({"others": others} if others else {})}
            self._claim([primary, *others])
        return {"ok": True}

    def hold(self, request: dict) -> dict:
        pid = int(request.get("pid", 0))
        if not self._pid_alive(pid):
            return {"ok": False, "reason": "hold pid is not alive"}
        owner = str(request["owner"])
        projects = [self._name(project) for project in request["projects"]]
        with self.lock:
            previous = self.holds.get(owner, {}).get("projects", [])
            self.holds[owner] = {"pid": pid, "projects": projects}
            self._claim(projects)
            self._unclaim(previous)
        return {"ok": True}

    def release(self, run_id: str) -> dict:
        """Drop a lease. Projects nothing else references close after RELEASE_GRACE_S (`closing`)."""
        with self.lock:
            lease = self.leases.pop(run_id, None)
            closing = self._unclaim([lease["primary"], *lease.get("others", [])]) if lease else []
        self._close_background(run_id)
        return {"ok": True, "closing": closing}

    def _close_background(self, run_id: str) -> None:
        """A run's background worker lives as long as its lease: close it (a busy one when its check ends)."""
        with self.lock:
            entries = list(self.entries.values())
        for entry in entries:
            with entry.condition:
                for slot in [s for s in entry.slots if s.lane == "background" and s.run == run_id]:
                    if slot.busy:
                        slot.stale = True
                        continue
                    with suppress(SessionError, OSError):
                        entry.server.close_doc(slot)
                    entry.slots.remove(slot)
                    self._free(slot)
                entry.condition.notify_all()

    def unhold(self, owner: str) -> dict:
        with self.lock:
            hold = self.holds.pop(owner, None)
            if hold:
                self._unclaim(hold["projects"])
        return {"ok": True}

    def _close_unreferenced(self, entry: _Entry) -> None:
        with entry.condition:
            if any(slot.busy for slot in entry.slots):
                return
            with self.lock:
                name = str(entry.project)
                if self._referenced_locked(name) or self.entries.get(name) is not entry:
                    return
                self.entries.pop(name)
            self._stop_entry(entry)  # under the condition, as before: no waiter takes a slot of a closing entry
        _log(f"closed: no run or queued row needs it ({entry.project.name})")

    def close_project(self, project: str) -> dict:
        """Close one ad hoc project now, when its one-off check is done: never one a lease or hold names, never a busy one."""
        with self.lock:
            entry = self.entries.get(str(Path(project).resolve()))
        if entry is not None and self._is_adhoc(entry):
            self._close_unreferenced(entry)
        return {"ok": True}

    def close_idle(self) -> dict:
        """Close now, without the grace period, every project no live lease or hold names: a campaign calls this
        between runs so nothing of a finished run stays in memory. A project a finished run leased is closed even
        while busy (its last background check outlives the run, and nobody is left to read the answer); an ad hoc
        project that is busy has a live client and is left alone."""
        self.reap_dead()
        with self.lock:
            entries = list(self.entries.values())
        for entry in entries:
            busy = any(slot.busy for slot in entry.slots)
            if not (busy and entry.was_referenced):
                self._close_unreferenced(entry)
                continue
            with entry.condition:
                with self.lock:
                    name = str(entry.project)
                    if self._referenced_locked(name) or self.entries.get(name) is not entry:
                        continue
                    self.entries.pop(name)
                self._stop_entry(entry)
                _log(f"closed: its run ended while a check was still running ({entry.project.name})")
        with self.lock:
            closed = [str(entry.project) for entry in entries if self.entries.get(str(entry.project)) is not entry]
        return {"ok": True, "closed": closed}

    def reap_dead(self) -> None:
        """Drop leases and holds whose process is gone; their projects start the grace countdown."""
        with self.lock:
            dead_runs = [key for key, lease in self.leases.items() if not self._pid_alive(lease["pid"])]
            dead = [lease for lease in self.leases.values() if not self._pid_alive(lease["pid"])]
            dead += [hold for hold in self.holds.values() if not self._pid_alive(hold["pid"])]
            self.leases = {key: value for key, value in self.leases.items() if self._pid_alive(value["pid"])}
            self.holds = {key: value for key, value in self.holds.items() if self._pid_alive(value["pid"])}
            for item in dead:
                self._unclaim([item["primary"], *item.get("others", [])] if "primary" in item else item["projects"])
        for run_id in dead_runs:
            self._close_background(run_id)

    # slots
    def _entry(self, project: Path, key: dict) -> _Entry:
        name = str(project)
        with self.lock:
            starting = self._starting.setdefault(name, threading.Lock())
        # Starting a server takes seconds: hold only this project's start lock, so status and other
        # projects are never kept waiting behind it.
        with starting:
            with self.lock:
                entry = self.entries.get(name)
                reason = None
                if entry is not None and (not entry.server.alive() or entry.key != key):
                    reason = "crashed" if not entry.server.alive() else "changed"
                    self.entries.pop(name)
            if entry is not None and reason is not None:
                self._stop_entry(entry)
                _log(f"server {project.name} restarted: {reason}")
                if reason == "changed":
                    changed = sorted(k for k in key if key[k] != entry.key.get(k))
                    raise SessionError("stale session: " + ", ".join(changed) + " changed; restarting it")
                entry = None
            if entry is None:
                server = LeanServer(project, self.logs / f"{project.name}.log")
                server.start()
                _log(f"server {project.name} started")
                entry = _Entry(project, key, server)
                server.open_gate = lambda timeout, entry=entry: self.budget.opening(entry.worker_gb, timeout)
                with self.lock:
                    if self.closing:
                        server.stop()
                        raise SessionError("session closing")
                    entry.was_referenced = self._referenced_locked(name)
                    self.entries[name] = entry
            entry.used = time.monotonic()
            return entry

    def _guard_prefix(self, entry: _Entry, request: dict) -> None:
        """The file above the target declaration is pinned for the whole run. Lean would re-elaborate
        a changed prefix correctly, but a changed prefix means something else is wrong, so the
        session refuses to vouch for it and the check is inconclusive."""
        sha, display = request.get("prefix_sha"), request["display"]
        if not sha:
            return
        pin = (request.get("run_id"), display)  # runs share the service; each run pins its own prefix
        known = entry.prefixes.setdefault(pin, sha)
        if known != sha:
            with entry.condition:
                entry.prefixes.pop(pin, None)  # the next request pins the prefix afresh
                for slot in list(entry.slots):
                    if slot.display != display:
                        continue
                    if slot.busy:
                        slot.stale = True
                        continue
                    with suppress(SessionError, OSError):
                        entry.server.close_doc(slot)
                    entry.slots.remove(slot)
                    self._free(slot)
            _log(f"documents for {display} closed: file prefix changed")
            raise SessionError("stale session: the file prefix changed")

    def _stop_entry(self, entry: _Entry) -> None:
        for slot in entry.slots:
            if slot.text is not None:
                with suppress(SessionError, OSError):
                    entry.server.close_doc(slot)
        entry.server.stop()
        for slot in entry.slots:
            self._free(slot)

    @staticmethod
    def _free(slot: _Doc) -> None:
        token, slot.token = slot.token, None
        if token is not None:
            token.release()

    def _workers(self) -> int:
        return sum(len([s for s in e.slots if s.text is not None]) for e in self.entries.values())

    def _run_busy(self, entry: _Entry, run: str | None, lane: str = "model") -> int:
        """Busy `lane` workers of `run` on this toolchain. Caller holds `self.lock` or `entry.condition`."""
        return sum(slot.busy and slot.run == run for slot in entry.lane_slots(lane))

    def _may_open(
        self, entry: _Entry, lane: str = "model", reserve: bool = False, run: str | None = None
    ) -> str | None:
        """None when another worker fits; otherwise why not."""
        background = lane == "background"
        name = str(entry.project)
        leases = sum(name == lease["primary"] for lease in self.leases.values())
        if background:
            # Each run has one background worker of its own, never another run's; work with no run (holds, ad hoc) shares one.
            if len([slot for slot in entry.lane_slots("background") if slot.run == run]) >= OTHER_WORKERS:
                return "slots"
        else:
            held = any(name in hold["projects"] for hold in self.holds.values())
            if leases:
                limit = PRIMARY_MAX_WORKERS * leases  # each leasing run gets its own share
            else:
                limit = PRIMARY_MAX_WORKERS if held or self._is_adhoc(entry) else PRIMARY_MIN_WORKERS
            if len(entry.lane_slots("model")) >= limit:
                return "slots"
            if run is not None and self._run_busy(entry, run) >= PRIMARY_MAX_WORKERS:
                return "slots"
        free, _ = self.mem_fn()
        if free is not None and (free - entry.worker_gb < RESERVE_GB or _under_pressure()):
            return f"memory ({free:.1f} GB available)"
        if reserve:
            token = self.budget.acquire(background)
            if token is None:
                return f"machine workers ({self.budget.limit} open across runs)"
            self._reserved = token
        elif not self.budget.available(background):
            return f"machine workers ({self.budget.limit} open across runs)"
        return None

    def _new_slot(
        self, entry: _Entry, lane: str, request_class: str = "opportunistic", run: str | None = None
    ) -> tuple[_Doc | None, str | None]:
        """A new busy slot in `lane`, or (None, why not). Caller holds `entry.condition` and `self.lock`."""
        if request_class == "ds_experiment" and self._ds_compiling_locked().get(run, 0) >= DS_LEAN_LIMIT:
            return None, "one DeepSeek Lean compilation"
        blocked = self._may_open(entry, lane, reserve=True, run=run)
        if blocked is not None:
            return None, blocked
        self.counter += 1
        slot = entry.server.doc((entry.project / "ArenaScratch" / f"Session{self.counter}.lean").as_uri())
        slot.busy = True
        slot.lane = lane
        slot.request_class = request_class
        slot.run = run
        slot.token, self._reserved = self._reserved, None
        entry.slots.append(slot)
        return slot, None

    def _held(self) -> dict[str | None, int]:
        """Open model workers per run (busy, or idle and still last used by that run), over every toolchain."""
        with self.lock:
            counts: dict[str | None, int] = {}
            for other in self.entries.values():
                for slot in other.slots:
                    if slot.lane == "model" and (slot.busy or slot.text is not None):
                        counts[slot.run] = counts.get(slot.run, 0) + 1
            return counts

    def _ds_compiling_locked(self) -> dict[str | None, int]:
        counts: dict[str | None, int] = {}
        for other in self.entries.values():
            for slot in other.slots:
                if slot.busy and slot.request_class == "ds_experiment":
                    counts[slot.run] = counts.get(slot.run, 0) + 1
        return counts

    def _ds_compiling_except(self, slot: _Doc, run: str | None) -> int:
        return sum(
            other.busy and other.request_class == "ds_experiment" and other.run == run and other is not slot
            for entry in self.entries.values()
            for other in entry.slots
        )

    def _ds_compiling(self) -> dict[str | None, int]:
        """Executing DeepSeek Lean compilations per run. Priority never interrupts one of them."""
        with self.lock:
            return self._ds_compiling_locked()

    def _claim_slot(self, entry: _Entry, slot: _Doc, waiter: _Waiter, started: float) -> _Doc | None:
        with self.lock:
            if waiter.request_class == "ds_experiment" and self._ds_compiling_except(slot, waiter.run) >= DS_LEAN_LIMIT:
                return None
            slot.busy = True
            slot.run = waiter.run
            slot.request_class = waiter.request_class
            slot.queue_reason = waiter.queue_reason
        self._waited(entry, waiter.lane, started)
        return slot

    def _acquire(
        self,
        entry: _Entry,
        timeout: float,
        lane: str = "model",
        header: str | None = None,
        request_class: str = "opportunistic",
        run: str | None = None,
    ) -> _Doc:
        """A worker of `lane` for `request_class`. The highest queued class runs next, FIFO inside that class.
        An executing check is left to finish; this only chooses the next admission."""
        started = time.monotonic()
        deadline = started + timeout
        request_class = normalize_request_class(request_class)
        with entry.condition:
            entry.next_waiter += 1
            waiter = _Waiter(entry.next_waiter, request_class, lane, header, run)
            entry.waiters.append(waiter)
            entry.condition.notify_all()
            try:
                while True:
                    if not entry.server.alive():
                        raise SessionError("Lean server crashed")
                    ds_compiling = self._ds_compiling()
                    cap = PRIMARY_MAX_WORKERS if lane == "model" else OTHER_WORKERS
                    capped_runs = frozenset(
                        w.run for w in entry.waiters
                        if w.lane == lane and w.run is not None and self._run_busy(entry, w.run, lane) >= cap
                    )
                    chosen = select_waiter(
                        entry.waiters, ds_compiling=ds_compiling, lane=lane, capped_runs=capped_runs, held=self._held()
                    )
                    if request_class == "ds_experiment" and ds_compiling.get(run, 0) >= DS_LEAN_LIMIT:
                        waiter.queue_reason = "queued: one DeepSeek Lean compilation is in flight"
                    elif chosen is not None and chosen is not waiter:
                        waiter.queue_reason = f"queued behind {chosen.request_class}"
                    mine = [slot for slot in entry.lane_slots(lane) if lane == "model" or slot.run == run]
                    if chosen is waiter:
                        idle = [slot for slot in mine if not slot.busy]
                        capped = run in capped_runs
                        # A free worker already holding this header is always taken. A worker holding nothing costs no
                        # warm header either. Otherwise open a new worker while the caps allow; only at a cap is the
                        # least recently used header of another row evicted (below).
                        keep = [
                            slot for slot in idle
                            if header is None or slot.header == header or slot.text is None
                        ]
                        if keep and not capped:
                            slot = max(
                                keep,
                                key=lambda item: (header is not None and item.header == header, item.run == run, item.used),
                            )
                            claimed = self._claim_slot(entry, slot, waiter, started)
                            if claimed is not None:
                                return claimed
                            continue
                        with self.lock:
                            slot, blocked = self._new_slot(entry, lane, request_class, run)
                            if slot is not None:
                                opened = (len(entry.lane_slots(lane)), self._workers())
                        if slot is not None:
                            _log(
                                f"worker open {entry.project.name} slot {opened[0]}, {opened[1]} workers total"
                                + (f" ({lane} lane)" if lane != "model" else "")
                            )
                            claimed = self._claim_slot(entry, slot, waiter, started)
                            if claimed is not None:
                                return claimed
                            slot.busy = False
                            slot.request_class = "opportunistic"
                            with suppress(SessionError, OSError):
                                entry.server.close_doc(slot)
                            if slot in entry.slots:
                                entry.slots.remove(slot)
                            self._free(slot)
                            continue
                        if idle and not capped:
                            # At a cap with only other rows' headers free: evict one, a finished run's before a live
                            # run's, the least recently used first.
                            slot = max(idle, key=lambda item: (item.run not in self.leases, item.run == run, -item.used))
                            claimed = self._claim_slot(entry, slot, waiter, started)
                            if claimed is not None:
                                return claimed
                            continue
                        if capped:
                            waiter.queue_reason = waiter.queue_reason or "queued: run is at its model worker limit"
                        elif blocked == "one DeepSeek Lean compilation":
                            waiter.queue_reason = "queued: one DeepSeek Lean compilation is in flight"
                        elif blocked != "slots" and (
                            (not mine and self._evict_background(entry)) or self._evict_unleased(entry)
                        ):
                            continue
                        elif blocked != "slots" and not mine:
                            assert blocked is not None
                            self._refused(entry, blocked)
                            raise SessionError(f"no room for a Lean worker: {blocked}")
                        else:
                            waiter.queue_reason = waiter.queue_reason or "queued: no free worker"
                    if self.closing:
                        raise SessionError("session closing")
                    left = deadline - time.monotonic()
                    if left <= 0:
                        _log(f"timeout {entry.project.name}: no {lane} worker free within {timeout:.0f} s")
                        raise SessionError(
                            "every Lean worker was busy for too long"
                            if lane == "model"
                            else "the background Lean worker was busy for too long"
                        )
                    entry.condition.wait(min(left, 1.0))
            finally:
                entry.waiters.remove(waiter)
                entry.condition.notify_all()

    @staticmethod
    def _waited(entry: _Entry, lane: str, started: float) -> None:
        waited = time.monotonic() - started
        if waited > QUEUE_LOG_S:
            _log(f"{entry.project.name}: waited {waited:.0f} s for a {lane} worker")

    def _refused(self, entry: _Entry, blocked: str) -> None:
        _log(f"refused {entry.project.name}: no room for a Lean worker: {blocked}; {self._workers()} workers open")

    def _evict_background(self, keep: _Entry) -> bool:
        """Close the longest-idle background worker of another project, never a busy or model worker."""
        with self.lock:
            idle = [
                (slot.used, other, slot)
                for other in self.entries.values()
                if other is not keep
                for slot in other.slots
                if not slot.busy and slot.text is not None and slot.lane == "background"
            ]
            if not idle:
                return False
            _, other, slot = min(idle, key=lambda item: item[0])
            # Lock order is entry then session everywhere else, so only try here.
            if not other.condition.acquire(blocking=False):
                return False
            try:
                if slot.busy:
                    return False
                other.server.close_doc(slot)
                other.slots.remove(slot)
                self._free(slot)
                _log(f"background worker evicted from {other.project.name} to make room for {keep.project.name}")
            finally:
                other.condition.release()
            return True

    def _evict_unleased(self, keep: _Entry) -> bool:
        """Close the longest-idle model worker of a project no running run uses as its primary toolchain (a pre-warm
        or hold for a row that has not started), so a starting run is never refused while such workers sit idle."""
        with self.lock:
            primaries = {lease["primary"] for lease in self.leases.values()}
            idle = [
                (slot.used, other, slot)
                for other in self.entries.values()
                if other is not keep and str(other.project) not in primaries
                for slot in other.slots
                if not slot.busy and slot.text is not None
            ]
            if not idle:
                return False
            _, other, slot = min(idle, key=lambda item: item[0])
            if not other.condition.acquire(blocking=False):
                return False
            try:
                if slot.busy:
                    return False
                other.server.close_doc(slot)
                other.slots.remove(slot)
                self._free(slot)
                _log(f"idle worker evicted from {other.project.name} to make room for {keep.project.name}")
            finally:
                other.condition.release()
            return True

    def _release(self, entry: _Entry, slot: _Doc) -> None:
        with entry.condition:
            slot.busy = False
            slot.used = time.monotonic()
            if slot.stale:
                with suppress(SessionError, OSError):
                    entry.server.close_doc(slot)
                if slot in entry.slots:
                    entry.slots.remove(slot)
                self._free(slot)
            entry.condition.notify_all()

    # request
    def check(self, request: dict, then: Callable[[_Entry, _Doc], dict] | None = None) -> dict:
        """One check. `then` runs on the same worker while it is still held, after a check that did not time out;
        its fields are added to the reply."""
        if request.get("protocol") != PROTOCOL:
            return {"ok": False, "reason": "protocol mismatch"}
        project = Path(request["project"]).resolve()
        key = request["fingerprint"]
        if key.get("code") != code_sha():
            return {"ok": False, "stale": True, "reason": "stale session: the evaluator changed since the run started"}
        timeout = float(request.get("timeout", 180))
        lane = "background" if request.get("lane") == "background" else "model"
        if request.get("lane") == "batch":
            reply = self.check({**request, "lane": "background"})
            return {**reply, "engine": "lsp", "lane": "background"}
        header_end = request.get("header_end")
        header_end = header_end if isinstance(header_end, int) and 0 < header_end <= len(request["text"]) else None
        queued_at = time.monotonic()
        try:
            entry = self._entry(project, key)
            self._guard_prefix(entry, request)
            # The wait for a worker has its own limit; the check's timeout starts once the worker is held.
            request_class = normalize_request_class(request.get("request_class"))
            queue = MODEL_QUEUE_TIMEOUT if lane == "model" else timeout + OPEN_TIMEOUT
            gate = None
            if request_class == "salvage":  # may be asked to come back later: never holds the caller for minutes
                queue = gate = SALVAGE_WAIT
            slot = self._acquire(
                entry, queue, lane, request["text"][:header_end] if header_end else None, request_class,
                request.get("run_id"),
            )
            queue_seconds = round(time.monotonic() - queued_at, 3)
        except SessionError as error:
            return _admission_reply(error)
        except OSError as error:
            return {
                "ok": False,
                "reason": f"cannot start Lean: {error}",
                "outcome": "inconclusive",
                "cause": "worker",
                "admission": "denied",
            }
        try:
            fresh = slot.text is None
            slot.display = request["display"]
            outcome = entry.server.check(
                slot, request["text"], timeout, header_end, run_id=request.get("run_id"), gate_timeout=gate
            )
            extra = then(entry, slot) if then is not None and not outcome.get("timeout") else {}
        except SessionError as error:
            return _admission_reply(error)
        finally:
            self._release(entry, slot)
        if outcome.get("timeout"):
            self._measure(entry)
            _log(
                f"timeout {entry.project.name}: check ran past {timeout:.1f} s ({lane} lane"
                + (", worker kept warm)" if outcome.get("warm_kept") else ", worker closed)")
            )
            return {
                "ok": True,
                "timeout": True,
                "warm_kept": bool(outcome.get("warm_kept")),
                "header_seconds": outcome.get("header_seconds"),
                "header_wait_seconds": outcome.get("header_wait_seconds"),
                "queue_seconds": queue_seconds,
                "partial": outcome.get("partial", []),
                "progress_line": outcome.get("progress_line"),
                "partial_output": render(outcome.get("partial", []), request["text"], request["display"])[1],
                "lane": lane,
            }
        returncode, text = render(outcome["diagnostics"], request["text"], request["display"])
        self._measure(entry)
        return {
            "ok": True,
            "returncode": returncode,
            "output": text,
            "seconds": outcome["seconds"],
            "new_worker": fresh,
            "header_seconds": outcome.get("header_seconds"),
            "header_wait_seconds": outcome.get("header_wait_seconds"),
            "queue_seconds": queue_seconds,
            "lane": lane,
            "request_class": slot.request_class,
            "admission": "admitted",
            **({"queue_reason": slot.queue_reason} if slot.queue_reason else {}),
            "changed_from_line": outcome.get("changed_from_line"),
            "unchanged": bool(outcome.get("unchanged")),
            "messages": len(outcome["diagnostics"]),
            **extra,
        }

    def goal(self, request: dict) -> dict:
        """The check's reply plus the goals at a position, asked on the worker that just checked the text."""
        timeout = float(request.get("timeout", 180))

        def ask(entry: _Entry, slot: _Doc) -> dict:
            position = _position(request["text"], request["position"]["line"], request["position"]["column"])
            params = {"textDocument": {"uri": slot.uri}, "position": position}
            try:
                plain = entry.server._request("$/lean/plainGoal", params, timeout).get("result") or {}
                term = entry.server._request("$/lean/plainTermGoal", params, timeout).get("result") or {}
            except TimeoutError:
                return {"timeout": True, "warm_kept": True, "goals": [], "rendered": None, "term_goal": None}
            return {"goals": plain.get("goals") or [], "rendered": plain.get("rendered"), "term_goal": term.get("goal")}

        return self.check(request, then=ask)

    def try_snippets(self, request: dict) -> dict:
        if request.get("protocol") != PROTOCOL:
            return {"ok": False, "reason": "protocol mismatch"}
        if request.get("fingerprint", {}).get("code") != code_sha():
            return {"ok": False, "stale": True, "reason": "stale session: the evaluator changed since the run started"}
        snippets = request.get("snippets") or []
        if not isinstance(snippets, list) or not 1 <= len(snippets) <= TRY_MAX_SNIPPETS:
            return {"ok": False, "reason": f"try accepts 1 to {TRY_MAX_SNIPPETS} snippets"}
        project = Path(request["project"]).resolve()
        lane = "background" if request.get("lane") == "background" else "model"
        try:
            entry = self._entry(project, request["fingerprint"])
            self._guard_prefix(entry, request)
            hole = request["hole"]
            header_end = request.get("header_end")
            header = request["text"][:header_end] if isinstance(header_end, int) else None
            slot = self._acquire(
                entry, MODEL_QUEUE_TIMEOUT, lane, header, normalize_request_class(request.get("request_class")),
                request.get("run_id"),
            )
        except SessionError as error:
            return _admission_reply(error)
        except OSError as error:
            return {
                "ok": False,
                "reason": f"cannot start Lean: {error}",
                "outcome": "inconclusive",
                "cause": "worker",
                "admission": "denied",
            }
        results = []
        fresh = slot.text is None
        header_seconds = None
        try:
            hole = request["hole"]
            for snippet in snippets:
                variant = _replace_hole(request["text"], hole, snippet)
                started = time.monotonic()
                outcome = entry.server.check(slot, variant, float(request.get("timeout", 180)), header_end)
                if outcome.get("timeout"):
                    self._measure(entry)
                    header_seconds = header_seconds or outcome.get("header_seconds")
                    results.append({"timeout": True, "seconds": round(time.monotonic() - started, 3)})
                    continue
                header_seconds = header_seconds or outcome.get("header_seconds")
                code, output = render(outcome["diagnostics"], variant, request["display"])
                end_text = (
                    "".join(variant.splitlines(keepends=True)[: hole["line"]])
                    + variant.splitlines(keepends=True)[hole["line"]][: hole["column"]]
                    + snippet
                )
                position = _position(end_text, hole["line"] + snippet.count("\n"), len(snippet.rsplit("\n", 1)[-1]))
                try:
                    reply = (
                        entry.server._request(
                            "$/lean/plainGoal",
                            {"textDocument": {"uri": slot.uri}, "position": position},
                            float(request.get("timeout", 180)),
                        ).get("result")
                        or {}
                    )
                    goals_after = reply.get("rendered") if reply.get("goals") else None
                except TimeoutError:
                    self._measure(entry)
                    results.append({"timeout": True, "seconds": round(time.monotonic() - started, 3)})
                    continue
                results.append(
                    {
                        "returncode": code,
                        "output": output,
                        "goals_after": goals_after,
                        "seconds": round(time.monotonic() - started, 3),
                        "timeout": False,
                    }
                )
            self._measure(entry)
            return {"ok": True, "results": results, "lane": lane, "new_worker": fresh, "header_seconds": header_seconds}
        except SessionError as error:
            return _admission_reply(error)
        except OSError as error:
            return _denied(f"cannot start Lean: {error}")
        finally:
            self._release(entry, slot)

    def warm(self, request: dict) -> dict:
        """Open up to `slots` model-lane workers on one project, each loaded with the header only, in parallel.
        With `"lane": "background"` it warms that toolchain's background worker (one) instead."""
        if request.get("protocol") != PROTOCOL:
            return {"ok": False, "reason": "protocol mismatch"}
        project = Path(request["project"]).resolve()
        key = request["fingerprint"]
        if key.get("code") != code_sha():
            return {"ok": False, "stale": True, "reason": "stale session: the evaluator changed since the run started"}
        text, header_end = request["text"], request.get("header_end")
        if not isinstance(header_end, int) or not 0 < header_end <= len(text):
            return {"ok": False, "reason": "warm needs a header_end inside the text"}
        header = text[:header_end]
        timeout = float(request.get("timeout", OPEN_TIMEOUT))
        try:
            entry = self._entry(project, key)
            self._guard_prefix(entry, request)
        except SessionError as error:
            return _admission_reply(error)
        except OSError as error:
            return _denied(f"cannot start Lean: {error}")
        lane = "background" if request.get("lane") == "background" else "model"
        allowed = OTHER_WORKERS if lane == "background" else PRIMARY_MAX_WORKERS
        wanted = max(0, min(int(request.get("slots", 1)), allowed))
        seconds: list[float] = []
        failed: list[str] = []
        lock = threading.Lock()
        threads: list[threading.Thread] = []

        def open_one(slot: _Doc, number: int) -> None:
            started = time.monotonic()
            try:
                took = entry.server.open_header(slot, header, timeout)
                _log(f"header open run={request.get('run_id') or 'ad-hoc'} {Path(slot.uri).name}: {took:.1f} s")
                _log(f"warm {project.name} slot {number} ready in {took:.1f} s")
                with lock:
                    seconds.append(took)
            except (SessionError, OSError) as error:
                _log(f"warm {project.name} slot {number} failed after {time.monotonic() - started:.1f} s: {error}")
                with lock:
                    failed.append(str(error)[:200])
                with entry.condition:
                    if slot in entry.slots:
                        entry.slots.remove(slot)
                    self._free(slot)
            finally:
                slot.opening = False
                self._release(entry, slot)

        def own() -> list[_Doc]:  # a background worker is the run's own; model workers are counted per toolchain
            return [s for s in entry.lane_slots(lane) if lane == "model" or s.run == request.get("run_id")]

        with entry.condition:
            while len(own()) < wanted:
                with self.lock:
                    slot, blocked = self._new_slot(entry, lane, run=request.get("run_id"))
                if slot is None:
                    if blocked is not None and blocked != "slots":
                        self._refused(entry, blocked)
                        failed.append(f"no room for a Lean worker: {blocked}")
                    break
                number = len(own())
                _log(f"warm {project.name} slot {number} opening" + (" (background lane)" if lane != "model" else ""))
                slot.header = header
                slot.display = request.get("display")
                slot.opening = True
                thread = threading.Thread(target=open_one, args=(slot, number), daemon=True, name="lean-warm-op")
                threads.append(thread)
                thread.start()
        for thread in threads:
            thread.join()
        # Another run on this project may have opened the slots a moment ago and still be loading their header:
        # wait for those too, so a run starting beside it does not count 0 workers.
        with entry.condition:
            entry.condition.wait_for(
                lambda: not any(s.opening for s in entry.lane_slots(lane)), timeout=timeout)
            ready = len([s for s in entry.lane_slots(lane) if s.text is not None and not s.opening])
        self._measure(entry)
        reply = {
            "ok": True,
            "workers": ready,
            "seconds": sorted(seconds),
            "failed": failed,
            "allowed": allowed,
        }
        if failed:
            memory = any("memory" in item for item in failed)
            reply.update(outcome="inconclusive", cause="resource" if memory else "worker", admission="denied")
        return reply

    def _measure(self, entry: _Entry) -> None:
        with entry.condition:
            opened = len([s for s in entry.slots if s.text is not None])
        if not opened:
            return
        try:
            readings = self.pss_fn(entry.server.pgid).values()
        except (OSError, TypeError, ValueError):
            return
        values = [
            value
            for value in readings
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0
        ]
        if not values:
            return
        measured = max(0.5, sum(values) / opened, max(values))
        with entry.condition:
            entry.worker_gb = measured if not entry.worker_gb_samples else max(entry.worker_gb, measured)
            entry.worker_gb_samples += 1
            entry.worker_gb_source = "conservative PSS planning high-water"

    def status(self) -> dict:
        with self.lock:
            leases = {key: dict(value) for key, value in self.leases.items()}
            holds = {key: dict(value) for key, value in self.holds.items()}
            entries = list(self.entries.values())
        # /proc is read outside the lock, once per server: a status call must stay quick while the service is busy
        trees = {id(entry): process_tree(entry.server.pgid) for entry in entries}
        available, swap = self.mem_fn()
        external = self.external_fn({pid for tree in trees.values() for pid in tree})
        servers = []
        for entry in entries:
            readings = self.pss_fn(entry.server.pgid)
            lanes = {slot.uri: slot.lane for slot in list(entry.slots) if slot.text is not None}
            with entry.condition:
                busy = len([s for s in entry.slots if s.busy])
                estimate = round(entry.worker_gb, 3)
                estimate_source = entry.worker_gb_source
                estimate_samples = entry.worker_gb_samples
            workers = [
                {"pid": pid, "gb": round(gb, 3), "lane": lanes.get(self.document_fn(pid) or "")}
                for pid, gb in sorted(readings.items())
            ]
            servers.append(
                {
                    "project": str(entry.project),
                    "workers": workers,
                    "busy": busy,
                    "worker_gb_estimate": estimate,
                    "worker_gb_source": estimate_source,
                    "worker_gb_samples": estimate_samples,
                    "gb": round(sum(readings.values()), 2),
                    "pgid": entry.server.pgid,
                    "pids": trees[id(entry)],
                    "closes_in_s": None
                    if entry.unreferenced_since is None
                    else max(0, round(RELEASE_GRACE_S - (time.monotonic() - entry.unreferenced_since))),
                }
            )
        return {
            "pid": os.getpid(),
            "protocol": PROTOCOL,
            "code": code_sha(),
            "leases": leases,
            "holds": holds,
            "servers": servers,
            "mem_available_gb": available,
            "swap_used_gb": swap,
            "external_lean_gb": round(sum(external.values()), 3),
        }

    def log_pss(self) -> None:
        now = time.monotonic()
        if now - self.last_pss_log < PSS_LOG_S:
            return
        self.last_pss_log = now
        status = self.status()
        if not status["servers"] or not any(server["workers"] for server in status["servers"]):
            return
        path = self.directory / "pss.jsonl"
        with suppress(OSError):
            if path.exists() and path.stat().st_size > PSS_LOG_MAX_BYTES:
                os.replace(path, path.with_name("pss.jsonl.1"))
            row = {key: status[key] for key in ("mem_available_gb", "swap_used_gb", "external_lean_gb", "servers")}
            row["ts"] = time.time()
            with path.open("a") as handle:
                handle.write(json.dumps(row) + "\n")
            _log(f"Lean PSS: external {row['external_lean_gb']:.2f} GB; available {row['mem_available_gb']} GB")

    def reap_idle(self) -> None:
        """Close a project RELEASE_GRACE_S after its last lease or hold ended, or an ad hoc one after ADHOC_IDLE_S
        without a request. A busy project closes on the first tick after its request ends."""
        self.reap_dead()
        now = time.monotonic()
        with self.lock:
            entries = list(self.entries.values())
        for entry in entries:
            if entry.was_referenced:
                due = entry.unreferenced_since is not None and now - entry.unreferenced_since >= RELEASE_GRACE_S
            else:
                due = now - entry.used >= ADHOC_IDLE_S
            if due:
                self._close_unreferenced(entry)

    def should_exit(self) -> bool:
        with self.lock:
            empty = not self.entries and not self.leases and not self.holds
            if not empty:
                self.last_active = time.monotonic()
            return empty and time.monotonic() - self.last_active >= SERVICE_LINGER_S

    def pgids(self) -> list[int]:
        return [e.server.pgid for e in self.entries.values() if e.server.pgid]

    def pids(self) -> list[int]:
        """Every Lean process the session owns: servers and their workers."""
        return sorted({pid for e in list(self.entries.values()) for pid in process_tree(e.server.pgid)})

    def shutdown(self) -> None:
        self.closing = True
        _log("session shutdown")
        with self.lock:
            entries, self.entries = list(self.entries.values()), {}
        for entry in entries:
            self._stop_entry(entry)


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        try:
            request = json.loads(self.rfile.readline())
        except ValueError:
            return
        session = cast(_Server, self.server).session
        session.last_active = time.monotonic()  # any client keeps a lingering service from exiting under it
        op = request.get("op")
        try:
            if op == "check":
                reply = session.check(request)
            elif op == "goal":
                reply = session.goal(request)
            elif op == "try":
                reply = session.try_snippets(request)
            elif op == "warm":
                reply = session.warm(request)
            elif op == "status":
                reply = {"ok": True, **session.status()}
            elif op == "lease":
                reply = session.lease(request)
            elif op == "release":
                reply = session.release(str(request.get("run_id", "")))
            elif op == "hold":
                reply = session.hold(request)
            elif op == "unhold":
                reply = session.unhold(str(request.get("owner", "")))
            elif op == "close_idle":
                reply = session.close_idle()
            elif op == "close_project":
                reply = session.close_project(str(request.get("project", "")))
            elif op == "shutdown":
                reply = {"ok": True}
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            else:
                reply = {"ok": False, "reason": f"unknown operation {op!r}"}
        except Exception as error:  # a bug here must give a not-ok reply (inconclusive), never a wrong answer
            reply = {"ok": False, "reason": f"session error: {type(error).__name__}: {error}"[:300]}
        with suppress(OSError):
            self.wfile.write(json.dumps(reply).encode() + b"\n")


class _Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True
    session: Session


def socket_path(directory: Path | None = None) -> Path:
    path = (directory or service_dir()) / SOCKET_NAME
    if len(os.fsencode(path)) > SOCKET_LIMIT:
        raise SessionError(f"Lean service socket path exceeds {SOCKET_LIMIT} bytes: {path}")
    return path


def _probe(path: Path, timeout: float) -> dict | str:
    """The service's status reply, "absent" when nothing listens on the socket, or "busy" when something
    listens but gives no answer in time (a busy service must never be mistaken for a dead one)."""
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(timeout)
            connection.connect(str(path))
            connection.sendall(json.dumps({"op": "status", "protocol": PROTOCOL}).encode() + b"\n")
            line = connection.makefile("rb").readline()
    except (FileNotFoundError, ConnectionRefusedError):
        return "absent"
    except OSError:
        return "busy"
    try:
        reply = json.loads(line) if line else None
    except ValueError:
        return "busy"
    return reply if isinstance(reply, dict) and reply.get("ok") else "busy"


def _take_start_lock(directory: Path, blocking: bool = True) -> IO[str] | None:
    """The service directory's start lock, held until the returned file is closed (None: someone else holds it).
    A client holds it while it finds or starts the service, and a service while it exits."""
    lock = (directory / LOCK_NAME).open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
    except BlockingIOError:
        lock.close()
        return None
    return lock


def ensure_service(directory: Path | None = None, wait: float = 15.0) -> str:
    directory = directory or service_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = socket_path(directory)
    with cast(IO[str], _take_start_lock(directory)):
        deadline = time.monotonic() + wait
        status = _probe(path, 2.0)
        while status == "busy" and time.monotonic() < deadline:
            time.sleep(0.2)
            status = _probe(path, 2.0)
        if status == "busy":
            raise SessionError(f"the Lean service does not answer; see {directory / LOG_NAME}")
        if isinstance(status, dict):
            if status.get("protocol") == PROTOCOL and status.get("code") == code_sha():
                return str(path)
            if status.get("leases") or status.get("holds"):
                raise SessionError("the Lean service runs older code with live runs")
            request({"op": "shutdown", "protocol": PROTOCOL}, 2, str(path))
            stop_by = time.monotonic() + 20
            while _probe(path, 1.0) != "absent" and time.monotonic() < stop_by:
                time.sleep(0.05)
            if _probe(path, 1.0) != "absent":
                raise SessionError("old Lean service did not stop")
        path.unlink(missing_ok=True)  # nothing listens on it
        log = (directory / LOG_NAME).open("ab")
        try:
            subprocess.Popen(
                [sys.executable, "-m", "arena.lean_session", "serve", "--service-dir", str(directory)],
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        finally:
            log.close()
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            status = _probe(path, 0.5)
            if isinstance(status, dict) and status.get("code") == code_sha():
                return str(path)
            time.sleep(0.05)
        raise SessionError(f"Lean service did not become ready; see {directory / LOG_NAME}")


def serve(directory: Path) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    path = socket_path(directory)
    if isinstance(_probe(path, 2.0), dict):
        raise SessionError(f"a Lean service already answers on {path}")
    path.unlink(missing_ok=True)
    session = Session(directory)
    server = _Server(str(path), _Handler)
    server.session = session
    own_socket = path.stat().st_ino
    info = directory / INFO_NAME
    started = time.time()
    exiting: list[IO[str]] = []  # the start lock, held from the linger decision until the socket is gone

    def write_info() -> None:
        temporary = info.with_name(f"{INFO_NAME}.{os.getpid()}.tmp")
        temporary.write_text(
            json.dumps(
                {
                    "pid": os.getpid(),
                    "socket": str(path),
                    "code": code_sha(),
                    "protocol": PROTOCOL,
                    "pgids": session.pgids(),
                    "pids": session.pids(),
                    "started": started,
                }
            )
            + "\n"
        )
        os.replace(temporary, info)  # readers never see a half-written file

    def stop(*_args) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, stop)

    def socket_gone() -> bool:
        """True once this service's socket (or its directory) is deleted or replaced: no client can reach it again,
        and the linger exit below could never take the start lock in a deleted directory."""
        try:
            return path.stat().st_ino != own_socket
        except OSError:
            return True

    def watch() -> None:
        while not session.closing:
            if socket_gone():
                _log(f"service socket {path} is gone; exiting")
                stop()
                return
            session.reap_idle()
            session.log_pss()
            with suppress(OSError):
                write_info()
            if session.should_exit():
                # Exit only while no client is starting or finding the service (they hold the start lock).
                gate = _take_start_lock(directory, blocking=False)
                if gate is not None and session.should_exit():
                    exiting.append(gate)
                    stop()
                    return
                if gate is not None:
                    gate.close()
            time.sleep(1.0)

    write_info()
    _log(f"service up (pid {os.getpid()}, protocol {PROTOCOL})")
    threading.Thread(target=watch, daemon=True, name="watch").start()
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        session.shutdown()
        server.server_close()
        with suppress(OSError):
            if path.stat().st_ino == own_socket:  # never remove a newer service's socket
                path.unlink()
        with suppress(OSError, ValueError):
            if json.loads(info.read_text()).get("pid") == os.getpid():
                info.unlink()
        for gate in exiting:
            gate.close()
    return 0


def _is_service(pid: int, directory: Path) -> bool:
    try:
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    except OSError:
        return False
    words = [word.decode(errors="replace") for word in cmdline]
    return "arena.lean_session" in words and str(directory) in words


def stop_service(directory: Path | None = None, grace: float = 20.0) -> None:
    """Ask the service to shut down; if it does not, kill the pid recorded in service.json (after checking it is
    this directory's service), then any Lean process it recorded that outlived it."""
    directory = directory or service_dir()
    path, info_path = socket_path(directory), directory / INFO_NAME
    try:
        info = json.loads(info_path.read_text())
    except (OSError, ValueError):
        info = {}
    if _probe(path, 2.0) != "absent":
        request({"op": "shutdown", "protocol": PROTOCOL}, 2, str(path))
        deadline = time.monotonic() + grace
        while _probe(path, 1.0) != "absent" and time.monotonic() < deadline:
            time.sleep(0.05)
    pid = info.get("pid")
    if isinstance(pid, int) and running(pid) and _is_service(pid, directory):
        for number, wait in ((signal.SIGTERM, 5.0), (signal.SIGKILL, 5.0)):
            with suppress(ProcessLookupError, PermissionError):
                os.kill(pid, number)
            deadline = time.monotonic() + wait
            while running(pid) and time.monotonic() < deadline:
                time.sleep(0.05)
            if not running(pid):
                break
    for lean in info.get("pids", []):
        with suppress(OSError):
            if Path(f"/proc/{lean}/comm").read_text().strip() in ("lean", "lake"):
                os.kill(int(lean), signal.SIGKILL)
    if not (isinstance(pid, int) and running(pid)):
        if _probe(path, 1.0) == "absent":
            path.unlink(missing_ok=True)
        info_path.unlink(missing_ok=True)


# -- client --------------------------------------------------------------------------------------


def request(payload: dict, timeout: float, path: str | None = None) -> dict:
    """One round trip to the service; raises SessionError when no socket is configured."""
    path = path or os.environ.get(ENV)
    if not path:
        raise SessionError("no Lean session is configured")
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(timeout)
            connection.connect(path)
            connection.sendall(json.dumps(payload).encode() + b"\n")
            reader = connection.makefile("rb")
            line = reader.readline()
        return json.loads(line) if line else {"ok": False, "reason": "session closed the connection"}
    except (OSError, ValueError) as error:
        return {"ok": False, "reason": f"session unreachable: {type(error).__name__}"}


def configured() -> bool:
    return bool(os.environ.get(ENV))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("serve")
    run.add_argument("--service-dir", type=Path, required=True)
    args = parser.parse_args()
    return serve(args.service_dir)


if __name__ == "__main__":
    raise SystemExit(main())
