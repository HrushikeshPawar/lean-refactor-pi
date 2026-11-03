"""Fail-closed proof evaluation against immutable benchmark source.

Heartbeat and scalar scoring remain unavailable until the local measurement
matches the Arena worker. Compilation and token counts are still useful gates.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import tomllib
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from functools import cache, lru_cache
from pathlib import Path

from arena import text, vendor
from arena import text as agent_text
from arena.run_dir import Identity

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_ENV = "ARENA_BENCHMARK"
ALL_TOOLCHAINS_ENV = "ARENA_ALL_TOOLCHAINS"  # "1" for a run started with --all-toolchains
RUNS_ROOT = Path(os.environ.get("ARENA_RUNS_ROOT") or ROOT / "runs")  # where runs, caches and evaluations live; tests point it at a temp dir


def benchmark_path() -> Path:
    """The benchmark file: `ARENA_BENCHMARK` when set (`arena campaign --benchmark`), else `[tool.arena] benchmark` in pyproject.toml (relative to the repo root)."""
    if os.environ.get(BENCHMARK_ENV):
        return Path(os.environ[BENCHMARK_ENV]).resolve()
    with (ROOT / "pyproject.toml").open("rb") as handle:
        value = tomllib.load(handle).get("tool", {}).get("arena", {}).get("benchmark")
    if not value:
        raise RuntimeError("pyproject.toml is missing the required setting [tool.arena] benchmark")  # not-model-facing
    return ROOT / value
# not-model-facing: Lean code injected for heartbeat measurement.
_HEARTBEAT_WRAPPER_TEMPLATE = """open Lean Elab Command in
elab "arena_measure_heartbeats " cmd:command : command => do
  let t0 ← IO.getNumHeartbeats
  try
    elabCommand
      (← `(command|
        set_option Elab.async false in
        set_option maxHeartbeats @CAP@ in
        $cmd))
  finally
    let t1 ← IO.getNumHeartbeats
    logInfo m!"ARENA_HEARTBEATS {(t1 - t0) / 1000}"

arena_measure_heartbeats
"""


def heartbeat_wrapper(cap: int = 0) -> str:
    """The measuring wrapper; `cap` is Lean's maxHeartbeats for the measured command (0 = unlimited)."""
    return _HEARTBEAT_WRAPPER_TEMPLATE.replace("@CAP@", str(int(cap)))


HEARTBEAT_WRAPPER = heartbeat_wrapper()  # unlimited: the reference and scratch snippets


def candidate_heartbeat_cap(row: dict) -> int:
    """maxHeartbeats for a candidate check: `heartbeat_cap_multiplier` x the row's published reference
    heartbeats, at least `heartbeat_cap_floor`. 0 (unlimited) when the reference is unknown."""
    from arena.scoring import reference

    try:
        reference_heartbeats = reference(row["name"])[1]
    except (ValueError, KeyError):
        return 0
    numbers = agent_text.numbers()
    return max(int(numbers["heartbeat_cap_multiplier"] * reference_heartbeats), int(numbers["heartbeat_cap_floor"]))


_HEARTBEAT_LIMIT = re.compile(r"maximum number of heartbeats \((\d+)\) has been reached")  # not-model-facing: Lean message matcher
WRAPPER_LINES = HEARTBEAT_WRAPPER.count("\n")


def _proof_length(proof: str, statement: str | None = None) -> int:
    """Pinned token count. With the row's `statement`, only the text after it is counted.

    The pinned utility finds the end of the declaration at the first top-level `:=`; a statement that
    itself contains one (a `let x := ...` in the goal) would put the rest of the statement into the
    count. The published denominators count the proof only, so the statement is swapped for a neutral one.
    """
    if statement is not None and proof.startswith(statement):
        # not-model-facing: minimal Lean theorem text used by the source normalizer.
        proof = "theorem x : True" + proof[len(statement) :]
    module = vendor.checker()
    length = module._proof_length(proof)
    if length >= 10**9:
        raise ValueError(text.render("messages/errors.proof_utility_parse"))
    return length


_PRIVATE_DECL = re.compile(r"\A\s*(@\[[^\]]*\]\s*)*private\s")


def is_private_row(row: dict) -> bool:
    """The row's theorem is declared `private`, so Lean keeps it under a mangled `_private.…` name."""
    return bool(_PRIVATE_DECL.match(row["src"]))


def problem(name: str) -> dict:
    for line in benchmark_path().read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["name"] == name:
            return row
    raise ValueError(f"Unknown benchmark theorem: {name}")


def versions(row: dict) -> list[tuple[str, str]]:
    return [(version, commit) for pair in row["version_info"] for version, commit in pair.items()]


def run_versions(row: dict) -> list[tuple[str, str]]:
    """The toolchains a run compiles on: the measurement pin alone. Every listed pin is checked at submit time."""
    return [measure_version(row)]


class ProofValidityError(ValueError):
    """The submitted target text violates the proof validity rules."""


def validate_proof(row: dict, proof: str, allow_sorry: bool = False) -> int:
    statement = row["statement"]
    if not proof.startswith(statement):
        at = next(
            (i for i, (a, b) in enumerate(zip(statement, proof, strict=False)) if a != b),
            min(len(statement), len(proof)),
        )
        line = statement.count("\n", 0, at) + 1
        raise ValueError(
            text.render(
                "messages/errors.statement_modified_first",
                line=line,
                expected=repr(statement[at : at + 40]),
                actual=repr(proof[at : at + 40]),
            )
        )
    if not re.match(r"\s*:=", proof[len(statement) :]):
        raise ValueError(
            text.render(
                "messages/errors.statement_modified_suffix", suffix=repr(proof[len(statement) : len(statement) + 30])
            )
        )
    from arena.forbidden import forbidden_label, remove_comments

    clean = remove_comments(proof)
    if re.search(r"(?m)^(?:theorem|lemma|end|namespace|section|open|set_option)\b", clean[len(statement) :]):
        raise ValueError(text.render("messages/errors.extra_command"))
    label = forbidden_label(proof, allow_sorry)
    if label:
        raise ValueError(text.render("messages/errors.forbidden_construct", label=label))
    return _proof_length(proof, statement)


def workspace(row: dict, version: str, commit: str) -> Path:
    """Provisioned checkout of the row's source at the pinned commit, found through the registry."""
    from arena import environments

    return environments.resolve(row["source"], version, commit)


def all_toolchains() -> bool:
    """`arena run --all-toolchains`: the run also leases, warms and checks the row's other toolchains."""
    return os.environ.get(ALL_TOOLCHAINS_ENV) == "1"


def lease_projects(row: dict) -> str:
    """The workspace a run of `row` leases as its primary on the Lean service: the measurement pin's."""
    return str(workspace(row, *measure_version(row)))


def other_versions(row: dict) -> list[tuple[str, str]]:
    """The toolchains a run checks besides the measurement pin: every other listed pin with `--all-toolchains`,
    none without it."""
    if not all_toolchains():
        return []
    measured = measure_version(row)
    return [pair for pair in versions(row) if pair != measured]


def lease_others(row: dict) -> list[str]:
    """The provisioned workspaces of `other_versions`; an unprovisioned toolchain is left out (it stays unchecked)."""
    found = []
    for version, commit in other_versions(row):
        try:
            found.append(str(workspace(row, version, commit)))
        except FileNotFoundError:
            continue
    return found


def source_path(row: dict) -> str:
    """Path the candidate file has in the project. Standalone rows get a scratch path."""
    if row.get("file_path"):
        return row["file_path"]
    return "ArenaScratch/" + re.sub(r"[^A-Za-z0-9_.-]", "_", row["name"]) + ".lean"


def is_standalone(row: dict) -> bool:
    return not row.get("file_path")


_MEASURE_OVERRIDES = ROOT / "benchmark/derived/measure-versions.json"


def measure_version(row: dict) -> tuple[str, str]:
    """Toolchain for heartbeats: optional per-row override, otherwise the newest listed version.

    `benchmark/derived/measure-versions.json` is an optional per-row override (plan §7.2).
    """
    listed = versions(row)
    if _MEASURE_OVERRIDES.exists():
        wanted = json.loads(_MEASURE_OVERRIDES.read_text()).get(row["name"])
        if wanted:
            match = next((pair for pair in listed if pair[0] == wanted), None)
            if match is None:
                raise ValueError(
                    text.render("messages/errors.measure_version_missing", wanted=wanted, name=row["name"])
                )
            return match
    return max(listed, key=lambda pair: toolchain_key(pair[0]))


def toolchain_key(version: str) -> tuple[int, int, int, int, int]:
    """Sort Lean releases numerically, with each release candidate before its matching release."""
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?", version)
    if not match:
        raise ValueError(version)
    major, minor, patch, rc = match.groups()
    return int(major), int(minor), int(patch), int(rc is None), int(rc or 0)


_COMBINATOR_START = re.compile(r"(?:omit|include|open|variable|set_option|attribute|universe)\b")


def _prefix_combinator(before: str) -> int | None:
    """Start of an `omit ... in` / `include ... in` / `set_option ... in` command that ends `before`.

    Such a command applies to the next declaration, so inserted commands must go ahead of it.
    """
    lines = before.split("\n")
    if not re.search(r"(?:^|\s)in$", lines[-1].rstrip()):
        return None
    for back in range(1, min(6, len(lines)) + 1):
        if _COMBINATOR_START.match(lines[-back]):
            return len("\n".join(lines[: len(lines) - back])) + (1 if back < len(lines) else 0)
    return None


_IMPORT_LINE = re.compile(r"^(?:(?:public|meta|all) +)*import\b.*$", re.MULTILINE)
_LEAN_IMPORT = re.compile(r"^(?:(?:public|meta|all) +)*import +(?:Lean|Mathlib)\b", re.MULTILINE)
MODULE_SALT = "module-wrapper-v1"


@cache
def workspace_has_mathlib(path: str) -> bool:
    """True when the workspace's lake manifest lists a Mathlib package, so Lean is reachable through its imports."""
    try:
        packages = json.loads((Path(path) / "lake-manifest.json").read_text()).get("packages", [])
    except (OSError, ValueError):
        return False
    return any(str(package.get("name", "")).lower() == "mathlib" for package in packages)


def module_file_needs_lean(head: str, path: Path | str) -> bool:
    """True for module-system files in a workspace without Mathlib that import neither Lean nor Mathlib (Strata rows)."""
    return (
        re.search(r"^module\s*$", head, re.MULTILINE) is not None
        and not _LEAN_IMPORT.search(head)
        and not workspace_has_mathlib(str(path))
    )


def with_meta_lean(head: str) -> str:
    """Append `public meta import Lean` to the last import line (no line shift)."""
    last = list(_IMPORT_LINE.finditer(head))[-1]
    return head[: last.end()] + " public meta import Lean" + head[last.end() :]  # not-model-facing


def module_wrapper_salt(row: dict, version: str, commit: str) -> str:
    """Cache salt for rows whose Lean wrappers are rewritten, so every other row keeps its cache key."""
    built = candidate_file(row, row["src"], version, commit)
    return MODULE_SALT if built.get("meta_lean") else ""


def private_meta(inserted: str) -> str:
    """Helper defs private and meta, so they stay out of public signatures in module files."""
    return inserted.replace("\nmeta ", "\nprivate meta ")


def declaration_head(text: str, offset: int) -> int:
    """Start of the declaration at `offset`, including a doc comment and attributes right before it.

    Commands inserted ahead of a declaration (the heartbeat, context and profile wrappers) must
    go before its doc comment and attributes, which belong to the same command.
    """
    head = offset
    while True:
        before = text[:head].rstrip()
        if before.endswith("-/"):
            start = before.rfind("/--")
            if start == -1 or "/-" in before[start + 3 : -2]:
                return head
            head = start
        elif re.fullmatch(r"@\[[^\n]*\]", (last := before[before.rfind("\n") + 1 :]).strip()) and not re.search(
            r"\b(section|namespace)\b", last
        ):
            # Only a whole line that is an attribute list belongs to the declaration; a `]` that
            # ends a `variable` binder, or `@[expose] public section`, does not.
            head = before.rfind("\n") + 1
        elif (start := _prefix_combinator(before)) is not None:
            head = start
        else:
            return head


def locate_source(source: str, original: str, version: str) -> tuple[int, int]:
    """Span of the pinned declaration in `source`: an exact match, else a unique match up to whitespace.

    Rows pin the declaration text of their primary version; an older commit may differ in spacing
    only (for example a doubled space). Anything else, or several matches, is a modified file.
    """
    if source.count(original) == 1:
        start = source.index(original)
        return start, start + len(original)
    words = original.split()
    if words:
        pattern = re.compile(r"\s+".join(re.escape(word) for word in words))
        found = list(pattern.finditer(source))
        if len(found) == 1:
            return found[0].start(), found[0].end()
    raise ValueError(text.render("messages/errors.pinned_statement_missing", version=version))


def candidate_file(row: dict, proof: str, version: str, commit: str, truncate: bool = True) -> dict:
    """Pinned source with only the benchmark lines replaced.

    With `truncate`, everything after the target declaration is dropped so
    compile time never depends on later declarations. The returned text is the
    single file every compile and every goal lookup uses. Standalone rows
    (no file in the repository) are rebuilt as their header followed by the proof.
    """
    path = workspace(row, version, commit)
    body = proof.rstrip("\n")
    if is_standalone(row):
        header = row.get("header") or ""
        if not row.get("statement") or not header.strip():
            raise ValueError(agent_text.render("messages/errors.standalone_row"))
        return {
            "path": path,
            "text": header + body + "\n",
            "offset": len(header),
            "head": len(header),
            "start_line": header.count("\n") + 1,
            "end_line": header.count("\n") + 1 + body.count("\n"),
            "meta_lean": False,
        }
    if not row.get("start_line") or not row.get("end_line"):
        raise ValueError(agent_text.render("messages/errors.theorem_location_missing"))
    source = subprocess.run(
        ["git", "show", f"{commit}:{row['file_path']}"],
        cwd=path,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    offset, end = locate_source(source, row["src"], version)
    text = source[:offset] + body + source[end:]
    if truncate:
        text = text[: offset + len(body)] + "\n"
    start = source.count("\n", 0, offset) + 1
    head = declaration_head(text, offset)
    meta_lean = module_file_needs_lean(text[:head], path)
    if meta_lean:
        # One head for every Lean request on this file (probes, measured checks, goals, warm-up): the session pins
        # the prefix hash per file. The import adds no line, so every position keeps its line.
        patched = with_meta_lean(text[:head])
        shift = len(patched) - head
        text, offset, head = patched + text[head:], offset + shift, head + shift
    return {
        "path": path,
        "text": text,
        "offset": offset,
        "head": head,
        "start_line": start,
        "end_line": start + body.count("\n"),
        "meta_lean": meta_lean,
    }


_HEADER = re.compile(
    r"^(?P<file>.*?):(?P<line>\d+):(?P<column>\d+): (?P<severity>error|warning|info)(?:: ?|:)?(?P<rest>.*)$"
)
# Lean's command line prints informational messages without a position, so
# these would otherwise read as continuation lines of the previous diagnostic.
_UNPOSITIONED_INFO = re.compile(r"^(?:ARENA_[A-Z_]+\b|Try this:)")
# A goal state sits at the end of a message; it must survive whole for the reply to show its target.
_MESSAGE_LIMIT = 6000
_DIAGNOSTIC_LIMIT = 8


def parse_diagnostics(output: str) -> list[dict]:
    """Split Lean's textual output into one record per message."""
    found: list[dict] = []
    for line in output.splitlines():
        match = _HEADER.match(line)
        if match:
            found.append(
                {
                    "severity": match["severity"],
                    "line": int(match["line"]),
                    "column": int(match["column"]),
                    "message": [match["rest"]],
                }
            )
        elif _UNPOSITIONED_INFO.match(line):
            found.append({"severity": "info", "line": None, "column": None, "message": [line]})
        elif found:
            found[-1]["message"].append(line)
    for item in found:
        item["message"] = "\n".join(item["message"]).strip()
    return found


def map_measured_line(line: int, wrapper_start: int, wrapper_lines: int = WRAPPER_LINES) -> tuple[int, bool]:
    """Map a line of the heartbeat-wrapped file onto the candidate file.

    The wrapper is inserted at `wrapper_start`; later lines shift down by the
    wrapper's line count. A line inside the wrapper maps to its insertion point.
    """
    if line < wrapper_start:
        return line, False
    if line < wrapper_start + wrapper_lines:
        return wrapper_start, True
    return line - wrapper_lines, False


def structure_diagnostics(
    output: str,
    text: str,
    start_line: int,
    end_line: int,
    wrapper_start: int | None = None,
    report_start_line: int | None = None,
) -> dict:
    """Return headlines for the target declaration plus a count of the rest.

    `text` is the candidate file the diagnostics are about. `report_start_line`
    is where the target starts in the file the model can inspect (the primary
    version's); `file_line` is always expressed in that file, so a diagnostic
    from another toolchain still points at the right line for goal lookups.
    """
    lines = text.splitlines()
    shift = (report_start_line or start_line) - start_line
    inside: list[dict] = []
    goals, output = extract_goals(output, start_line + shift)
    outside = {"errors": 0, "warnings": 0, "first_error": None}
    for item in parse_diagnostics(output):
        if item["severity"] == "info":
            continue
        line, in_wrapper = map_measured_line(item["line"], wrapper_start) if wrapper_start else (item["line"], False)
        if in_wrapper:
            continue
        if start_line <= line <= end_line and item["severity"] != "info":
            message = item["message"]
            if len(message) > _MESSAGE_LIMIT:
                message = message[:_MESSAGE_LIMIT] + "… [truncated]"
            inside.append(
                {
                    "severity": item["severity"],
                    "file_line": line + shift,
                    "proof_line": line - start_line + 1,
                    "column": item["column"],
                    "message": message,
                    "source_line_text": lines[line - 1] if 0 < line <= len(lines) else "",
                }
            )
        elif item["severity"] == "error":
            outside["errors"] += 1
            outside["first_error"] = outside["first_error"] or f"line {line}: {item['message'].splitlines()[0]}"
        elif item["severity"] == "warning":
            outside["warnings"] += 1
    rank = {"error": 0, "warning": 1}
    ordered = sorted(inside, key=lambda item: (rank[item["severity"]], item["file_line"], item["column"]))
    return {
        "diagnostics": ordered[:_DIAGNOSTIC_LIMIT],
        "diagnostic_counts": {
            "errors": sum(i["severity"] == "error" for i in inside),
            "warnings": sum(i["severity"] == "warning" for i in inside),
            "omitted": max(0, len(ordered) - _DIAGNOSTIC_LIMIT),
        },
        "outside_target": outside,
        "goals": goals[:12],
        "error_headlines": [
            agent_text.render(
                "replies/check.diagnostic",
                file_line=i["file_line"],
                proof_line=i["proof_line"],
                message=i["message"].splitlines()[0] if i["message"] else "",
            )
            for i in ordered
            if i["severity"] == "error"
        ][:_DIAGNOSTIC_LIMIT],
    }


# Tactic positions: a line start (after a bullet), `by`, `<;>`, and the `=>` of a match or case arm
# (`| .inl h => sorry`, `case h => sorry`, `next => sorry`).
# not-model-facing: regex that locates Lean syntax positions for probe instrumentation.
_SORRY_TACTIC = re.compile(
    # not-model-facing: compiler-instrumentation pattern, not diagnostic prose.
    r"(?m)(^[ \t]*(?:[·.][ \t]*)?|\bby[ \t]+|<;>[ \t]*|"
    # not-model-facing: compiler-instrumentation pattern, not diagnostic prose.
    # not-model-facing: compiler-instrumentation pattern, not diagnostic prose.
    r"(?:\||\bcase\b|\bnext\b)[^\n=]*=>[ \t]*)sorry\b(?![_'])"
)
_GOAL_MARKER = re.compile(r"^ARENA_SORRY (\d+)$")
# A `sorry` directly after one of these is a term, where a bare tactic sequence is not valid.
# not-model-facing: regex that locates Lean term positions for probe instrumentation.
_TERM_BEFORE = re.compile(r"(?::=|[(,⟨↦]|\b(?:exact|refine|apply|use)|\bfun\b[^\n]*=>)\s*$")
# Diagnostics that only the instrumentation can produce; the probe then compiles the plain draft.
# not-model-facing: pattern for harness-origin errors, never shown to the model.
_HARNESS_ERROR = re.compile(r"Unknown identifier `trace(?:_state)?`|unexpected token ';'")


def instrument_sorries(proof: str) -> str:
    """Make each tactic-position `sorry` print its goals without moving any line.

    Lean's command line prints informational messages without positions, so
    each trace is preceded by a marker naming the proof line. In term position
    the trace block is wrapped in `by`, which is valid there and in tactic position alike.
    """

    def replace(match: re.Match) -> str:
        line = proof.count("\n", 0, match.start()) + 1
        # not-model-facing: generated Lean syntax used only by the compiler.
        block = f'trace "ARENA_SORRY {line}"; trace_state; sorry'
        prefix = match[1]
        term = "by" not in prefix and "<;>" not in prefix and _TERM_BEFORE.search(proof[: match.start()])
        return f"{prefix}(by {block})" if term else f"{prefix}({block})"

    return _SORRY_TACTIC.sub(replace, proof)


def extract_goals(output: str, start_line: int) -> tuple[list[dict], str]:
    """Pull marked goal traces out of Lean output; return them and the rest."""
    goals: list[dict] = []
    rest: list[str] = []
    current: dict | None = None
    for line in output.splitlines():
        marker = _GOAL_MARKER.match(line)
        if marker:
            current = {"proof_line": int(marker[1]), "file_line": start_line + int(marker[1]) - 1, "text": []}
            goals.append(current)
        elif current is not None and not _HEADER.match(line):
            current["text"].append(line)
        else:
            current = None
            rest.append(line)
    return (
        [
            {
                "file_line": item["file_line"],
                "proof_line": item["proof_line"],
                "goals": "\n".join(item["text"]).strip()[:1500],
            }
            for item in goals
        ],
        "\n".join(rest),
    )


class LeanInconclusive(ValueError):
    """Lean was not run or not completed for infrastructure reasons (admission denied or queued, worker lost).
    Never a proof verdict; `cause` and `admission` say why. A ValueError so callers that already refuse on a
    Lean timeout refuse here too."""

    def __init__(self, cause: str, admission: str, reason: str = ""):
        super().__init__(reason or f"Lean was not run: {cause}")  # log: internal error # not-model-facing
        self.cause, self.admission, self.reason = cause, admission, reason


def actor_request_class() -> str:
    """Class of a Lean request an agent's own tool call makes: the worker's DeepSeek class or Sol's."""
    return "ds_experiment" if Identity.from_env().actor != "sol" else "sol_foreground"


# How long a cold process may wait for the machine-wide loading gate; the Lean run itself has its own limit after it.
COLD_ADMISSION_SECONDS = {"full_check": 900.0, "sol_foreground": 60.0, "index": 300.0}  # other classes are refused at once


def _cold_admission(request_class: str) -> None:
    """The machine-wide memory admission every Lean worker passes (5 GB reserve, one loader at a time) before a
    cold process is spawned, with the call's class. Raises LeanInconclusive when it is refused."""
    from arena import lean_session

    wait = COLD_ADMISSION_SECONDS.get(request_class, 0.0)
    try:
        with lean_session.WorkerBudget().opening(lean_session.WORKER_GB, wait):
            pass
    except lean_session.SessionError as error:
        reason = str(error)
        raise LeanInconclusive("resource" if "memory" in reason else "worker", "denied", reason) from error


_FORCE_COLD: ContextVar[bool] = ContextVar("arena_force_cold", default=False)
_LAST = threading.local()


@contextmanager
def force_cold():
    """Compile with a fresh `lake env lean` even when a Lean session is configured."""
    token = _FORCE_COLD.set(True)
    try:
        yield
    finally:
        _FORCE_COLD.reset(token)


_OWN_CHILDREN: ContextVar[object | None] = ContextVar("arena_own_children", default=None)
_OWNED: dict[subprocess.Popen, object] = {}
_OWNED_LOCK = threading.Lock()
_CLOSED: set[object] = set()
_EVERYTHING = object()  # `kill_owned_children()` with no owner closes this: every owner's processes die


@contextmanager
def own_children(owner: object):
    """Cold `lean` processes started inside this block belong to `owner`: `kill_owned_children(owner)` stops them,
    and a parent exit takes them down too (they live in their own session, so a terminal Ctrl-C never reaches them)."""
    token = _OWN_CHILDREN.set(owner)
    try:
        yield
    finally:
        _OWN_CHILDREN.reset(token)


def kill_owned_children(owner: object = _EVERYTHING) -> None:
    """Kill the owner's cold `lean` process groups (every owner's by default) and refuse to start more for it."""
    with _OWNED_LOCK:
        _CLOSED.add(owner)
        procs = [proc for proc, who in _OWNED.items() if owner is _EVERYTHING or who is owner]
    for proc in procs:
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(proc.pid, signal.SIGKILL)


def reopen_owned_children() -> None:
    """Allow owned children again after a global `kill_owned_children()` (a new provision run, or a test)."""
    with _OWNED_LOCK:
        _CLOSED.discard(_EVERYTHING)


def _die_with_parent() -> None:
    try:
        import ctypes

        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


def last_lean_run() -> dict:
    """Which path the most recent `run_lean` on this thread took, and how long it took."""
    return dict(getattr(_LAST, "info", None) or {"path": "cold"})


@lru_cache(maxsize=16)
def _fingerprint(project: str) -> dict:
    from arena import lean_session

    return lean_session.fingerprint(Path(project))


DEFAULT_LEAN_TIMEOUT = 180


_TIME_CAP: ContextVar[int | None] = ContextVar("arena_lean_time_cap", default=None)


@contextmanager
def lean_time_cap(seconds: int):
    """Inside this block no Lean check may run longer than `seconds`, whatever the row's own limit is."""
    token = _TIME_CAP.set(seconds)
    try:
        yield
    finally:
        _TIME_CAP.reset(token)


def lean_timeout() -> int:
    """Seconds a model-lane Lean check may take: ARENA_LEAN_TIMEOUT (set per row after measuring it) or 180,
    and never more than an enclosing `lean_time_cap`."""
    try:
        value = max(1, int(os.environ.get("ARENA_LEAN_TIMEOUT", str(DEFAULT_LEAN_TIMEOUT))))
    except ValueError:
        value = DEFAULT_LEAN_TIMEOUT
    cap = _TIME_CAP.get()
    return value if cap is None else min(value, cap)


def reorder_lean_path(lean_path: str, project: Path) -> str:
    """Put the project's own build folder first (see `lean_session.reorder_lean_path`)."""
    from arena import lean_session

    return lean_session.reorder_lean_path(lean_path, project)


@lru_cache(maxsize=16)
def _lean_command(project: str) -> tuple[str, dict[str, str]]:
    """(lean binary, environment) for compiling directly in `project`; raises when the binary cannot be found."""
    try:
        done = subprocess.run(["lake", "env", "env", "-0"], cwd=project, capture_output=True, timeout=120)
        if done.returncode != 0:
            raise RuntimeError(f"`lake env` failed in {project}")  # not-model-facing
        env = dict(item.split("=", 1) for item in done.stdout.decode(errors="replace").split("\0") if "=" in item)
        lean_path = env.get("LEAN_PATH")
        if not lean_path:
            raise RuntimeError(f"`lake env` gave no LEAN_PATH in {project}")  # not-model-facing
        env["LEAN_PATH"] = reorder_lean_path(lean_path, Path(project))
        binary = env.get("LEAN") or ""
        if not binary and env.get("LEAN_SYSROOT"):
            binary = str(Path(env["LEAN_SYSROOT"]) / "bin" / "lean")
        binary = binary or shutil.which("lean", path=env.get("PATH")) or ""
        if not binary or not os.access(binary, os.X_OK):
            raise RuntimeError(f"Lean binary not found or not executable for {project}")  # not-model-facing
        return binary, env
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        raise RuntimeError(f"cannot locate the Lean binary for {project}: {error}") from error  # not-model-facing


def _run_cold(row: dict, project: Path, text: str, timeout: int) -> tuple[int, str] | None:
    scratch = RUNS_ROOT / "evaluations"
    scratch.mkdir(parents=True, exist_ok=True)
    binary, lean_env = _lean_command(str(project))
    with tempfile.TemporaryDirectory(prefix="arena-", dir=scratch) as directory:
        candidate = Path(directory) / Path(source_path(row)).name
        candidate.write_text(text, encoding="utf-8")
        # Own process group: on timeout the `lean` must die too, or it keeps running orphaned.
        command, env = [binary, str(candidate)], {**os.environ, **lean_env}
        owner = _OWN_CHILDREN.get()
        owned = owner is not None
        with _OWNED_LOCK:
            if owned and (owner in _CLOSED or _EVERYTHING in _CLOSED):
                raise RuntimeError("interrupted before Lean started")  # not-model-facing
            proc = subprocess.Popen(
                command,
                cwd=project,
                text=True,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                preexec_fn=_die_with_parent if owned else None,
            )
            if owned:
                _OWNED[proc] = owner
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return None
        except BaseException:
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            raise
        finally:
            with _OWNED_LOCK:
                _OWNED.pop(proc, None)
    return proc.returncode, (stdout + stderr).replace(str(candidate), source_path(row)).strip()


def _session_request(row: dict, project: Path, text: str, prefix_end: int | None) -> dict:
    return {
        "project": str(project),
        "fingerprint": _fingerprint(str(project)),
        "text": text,
        "display": source_path(row),
        "header_end": prefix_end,
        "prefix_sha": None if prefix_end is None else hashlib.sha256(text[:prefix_end].encode()).hexdigest()[:16],
    }


def run_lean(
    row: dict,
    project: Path,
    text: str,
    timeout: int | None = None,
    prefix_end: int | None = None,
    lane: str = "model",
    request_class: str | None = None,
) -> tuple[int, str] | None:
    """Compile `text` as the target's file inside the pinned project; None on timeout. Raises LeanInconclusive
    when admission is denied or queued out: a configured session that refuses is never bypassed by a cold run.
    An omitted `request_class` is "opportunistic".

    With a per-run Lean session configured, only the changed part of the file is
    re-elaborated by the session's server. If the session cannot answer, the check is
    inconclusive. `last_lean_run()` says which path ran. `prefix_end` is where the target
    declaration starts: the text before it is pinned, and a session whose prefix differs is stale;
    it is also the header a fresh session worker loads before the timeout starts counting.
    `lane` is "model" (the default) or "background" (extraction, cold verification): background work has
    one worker of its own and never takes the model's. `timeout` defaults to `lean_timeout()`.
    """
    from arena import lean_session

    timeout = lean_timeout() if timeout is None else timeout
    started = time.monotonic()
    info: dict = {"path": "cold"}
    request_class = request_class or "opportunistic"
    if lean_session.configured() and not _FORCE_COLD.get():
        payload = {
            **_session_request(row, project, text, prefix_end),
            "op": "check",
            "protocol": lean_session.PROTOCOL,
            "timeout": timeout,
            "lane": lane,
            "request_class": request_class,
            "row": row.get("name", "") if lane == "batch" else "",
            "toolchain": (project / "lean-toolchain").read_text().strip()
            if lane == "batch" and (project / "lean-toolchain").is_file()
            else "",
            "measure": "arena_measure_heartbeats" in text,
        }
        if payload["toolchain"].startswith("leanprover/lean4:"):
            payload["toolchain"] = payload["toolchain"].removeprefix("leanprover/lean4:")
        if run_id := os.environ.get(lean_session.RUN_ID_ENV):
            payload["run_id"] = run_id
        # queue for a worker + header open + the check (+ a restore after a timeout) + slack
        queue = lean_session.MODEL_QUEUE_TIMEOUT if lane == "model" else timeout + lean_session.OPEN_TIMEOUT
        wait = queue + lean_session.OPEN_TIMEOUT + 2 * timeout + 60
        reply = lean_session.request(payload, wait)
        if reply.get("ok"):
            _LAST.info = {
                "path": "session",
                "seconds": round(time.monotonic() - started, 2),
                "new_worker": reply.get("new_worker"),
                "changed_from_line": reply.get("changed_from_line"),
                "lane": reply.get("lane", lane),
                "engine": reply.get("engine", "lsp"),
            }
            if reply.get("partial_output") is not None:
                _LAST.info["partial_output"] = reply["partial_output"]
            if reply.get("progress_line") is not None:
                _LAST.info["progress_line"] = reply["progress_line"]
            if reply.get("header_seconds") is not None:
                _LAST.info["header_seconds"] = reply["header_seconds"]
            if reply.get("header_wait_seconds") is not None:
                _LAST.info["header_wait_seconds"] = reply["header_wait_seconds"]
            if reply.get("queue_seconds") is not None:
                _LAST.info["queue_seconds"] = reply["queue_seconds"]
            if reply.get("seconds") is not None:
                _LAST.info["check_seconds"] = reply["seconds"]
            if reply.get("warm_kept"):
                _LAST.info["warm_kept"] = True
            if reply.get("fallback"):
                _LAST.info["fallback"] = reply["fallback"]
            return None if reply.get("timeout") else (reply["returncode"], reply["output"])
        reason = str(reply.get("reason") or "session unavailable")[:200]
        if reply.get("admission") or reply.get("outcome") == "inconclusive":
            _LAST.info = {"path": "denied", "reason": reason, "seconds": round(time.monotonic() - started, 2)}
            raise LeanInconclusive(str(reply.get("cause") or "worker"), str(reply.get("admission") or "denied"), reason)
        _LAST.info = {"path": "denied", "reason": reason, "seconds": round(time.monotonic() - started, 2)}
        raise LeanInconclusive("worker", "denied", reason)
    try:
        _cold_admission(request_class)
    except LeanInconclusive as error:
        _LAST.info = {"path": "denied", "reason": error.reason, "seconds": round(time.monotonic() - started, 2)}
        raise
    done = _run_cold(row, project, text, timeout)
    _LAST.info = {**info, "seconds": round(time.monotonic() - started, 2)}
    return done


def warm_session(
    row: dict, version: str, commit: str, slots: int, lane: str = "model"
) -> dict | None:
    """Ask the run's Lean session to load the file header into `slots` workers, in parallel, before anything is
    checked. Builds the candidate file as `run_lean` does (the reference proof stands in for a draft). None when no
    session is configured; otherwise the daemon's reply (`ok`, `workers`, `seconds`, `failed`)."""
    from arena import lean_session

    if not lean_session.configured():
        return None
    built = candidate_file(row, row.get("src") or row.get("statement") or "", version, commit)
    payload = {
        **_session_request(row, built["path"], built["text"], built["head"]),
        "op": "warm",
        "protocol": lean_session.PROTOCOL,
        "slots": slots,
        "timeout": lean_session.OPEN_TIMEOUT,
        "lane": lane,
        "request_class": "opportunistic",
    }
    if run_id := os.environ.get(lean_session.RUN_ID_ENV):
        payload["run_id"] = run_id
    return lean_session.request(payload, lean_session.OPEN_TIMEOUT + 120)


def lean_goals(
    row: dict, project: Path, text: str, prefix_end: int, line: int, column: int, timeout: int | None = None
) -> dict | None:
    """Ask the configured LSP session for goals at a code-point position; no cold compile."""
    from arena import lean_session

    if not lean_session.configured():
        return None
    payload = {
        **_session_request(row, project, text, prefix_end),
        "op": "goal",
        "protocol": lean_session.PROTOCOL,
        "position": {"line": line, "column": column},
        "timeout": lean_timeout() if timeout is None else timeout,
        "lane": "model",
        "request_class": actor_request_class(),
    }
    if run_id := os.environ.get(lean_session.RUN_ID_ENV):
        payload["run_id"] = run_id
    return lean_session.request(
        payload, lean_session.MODEL_QUEUE_TIMEOUT + lean_session.OPEN_TIMEOUT + 2 * payload["timeout"] + 60
    )


def lean_try(
    row: dict, project: Path, text: str, prefix_end: int, hole: dict, snippets: list[str], timeout: int | None = None
) -> dict | None:
    """Run snippets at a hole on the configured LSP session; no cold compile."""
    from arena import lean_session

    if not lean_session.configured():
        return None
    payload = {
        **_session_request(row, project, text, prefix_end),
        "op": "try",
        "protocol": lean_session.PROTOCOL,
        "hole": hole,
        "snippets": snippets,
        "timeout": lean_timeout() if timeout is None else timeout,
        "lane": "model",
        "request_class": actor_request_class(),
    }
    if run_id := os.environ.get(lean_session.RUN_ID_ENV):
        payload["run_id"] = run_id
    return lean_session.request(
        payload,
        lean_session.MODEL_QUEUE_TIMEOUT + lean_session.OPEN_TIMEOUT + (len(snippets) + 1) * payload["timeout"] + 60,
    )


def compile_version(
    row: dict,
    proof: str,
    version: str,
    commit: str,
    measure: bool = False,
    probe: bool = False,
    report_start_line: int | None = None,
    lane: str = "model",
    request_class: str | None = None,
    uncapped: bool = False,
) -> dict:
    """Compile one version. A measured candidate check runs under `candidate_heartbeat_cap`; `uncapped`
    (the reference) keeps maxHeartbeats 0."""
    prepared_at = time.monotonic()
    built = candidate_file(row, proof, version, commit)
    preparation_seconds = round(time.monotonic() - prepared_at, 3)

    def assemble(instrument: bool) -> str:
        text = built["text"]
        if probe and instrument:
            body = proof.rstrip("\n")
            text = text[: built["offset"]] + instrument_sorries(body) + text[built["offset"] + len(body) :]
        if measure:
            wrapper = HEARTBEAT_WRAPPER if uncapped else heartbeat_wrapper(candidate_heartbeat_cap(row))
            text = text[: built["head"]] + wrapper + text[built["head"] :]
        return text

    wrapper_start = built["text"][: built["head"]].count("\n") + 1 if measure else None
    prefix_end = built["head"]
    timeout = lean_timeout()
    try:
        output = run_lean(
            row, built["path"], assemble(True), timeout=timeout, prefix_end=prefix_end, lane=lane, request_class=request_class
        )
        if output is not None and probe and output[0] != 0 and _HARNESS_ERROR.search(output[1]):
            # Harness-origin error: the model must see only the plain draft's own result.
            output = run_lean(
                row, built["path"], assemble(False), timeout=timeout, prefix_end=prefix_end, lane=lane, request_class=request_class
            )
    except LeanInconclusive as error:
        return {
            "passed": False,
            "outcome": "inconclusive",
            "cause": error.cause,
            "admission": error.admission,
            "retryable": True,
            "error": agent_text.render("messages/errors.lean_admission", cause=error.cause, admission=error.admission),
            "lean": {**last_lean_run(), "candidate_prepare_seconds": preparation_seconds},
        }
    lean_run = last_lean_run()
    lean_run["candidate_prepare_seconds"] = preparation_seconds
    if output is None:
        error = agent_text.render("messages/errors.lean_timeout", timeout=timeout)
        partial = str(lean_run.get("partial_output") or "").strip()
        progress = lean_run.get("progress_line")
        if partial:
            tail = "\n".join(partial.splitlines()[-int(agent_text.numbers()["timeout_partial_lines"]) :])
            error += " " + agent_text.render("messages/errors.lean_timeout_partial", partial=tail)
        if progress is not None:
            at = map_measured_line(progress, wrapper_start)[0] if wrapper_start else progress
            error += " " + agent_text.render(
                "messages/errors.lean_timeout_progress", line=max(1, at - built["start_line"] + 1)
            )
        return {
            "passed": False,
            "outcome": "inconclusive",
            "timeout": True,
            "cause": "timeout",
            "retryable": True,
            "error": error,
            "partial_output": partial or None,
            "progress_line": progress,
            "lean": lean_run,
        }
    returncode, output = output
    match = re.search(r"ARENA_HEARTBEATS (\d+)", output) if measure else None
    passed = returncode == 0 and (not measure or match is not None)
    structured = structure_diagnostics(
        output, built["text"], built["start_line"], built["end_line"], wrapper_start, report_start_line
    )
    result = {
        "passed": passed,
        "exit_code": returncode,
        "heartbeats": int(match.group(1)) if match else None,
        **structured,
        "raw_output": output,
        "lean": lean_run,
    }
    if passed:
        result.update(outcome="passed", cause=None, retryable=False)
    else:
        result["error_headlines"] = [
            headline + " " + agent_text.render("messages/errors.heartbeat_cap")
            if _HEARTBEAT_LIMIT.search(headline) else headline
            for headline in result["error_headlines"]
        ]
        diagnostics = [item for item in parse_diagnostics(output) if item["severity"] == "error"]
        resource_error = re.compile(
            r"(?im)^\s*(?:\(kernel\)\s*|(?:fatal\s+)?error:\s*|Lean:\s*)*"  # log: regex # not-model-facing
            r"(?:out of memory|failed to allocate memory|cannot allocate memory|resource temporarily unavailable)\b"
        )
        target_errors = [
            item for item in diagnostics
            for line, in_wrapper in [map_measured_line(item["line"], wrapper_start)
                                     if wrapper_start is not None else (item["line"], False)]
            if not in_wrapper and built["start_line"] <= line <= built["end_line"]
        ]
        target_error = any(not resource_error.search(item["message"]) for item in target_errors)
        wrapper_error = wrapper_start is not None and any(
            item["severity"] == "error" and map_measured_line(item["line"], wrapper_start)[1]
            for item in parse_diagnostics(output)
        )
        if returncode == 1 and target_error:
            cause = "proof_error"
        elif returncode not in (0, 1):
            cause = "worker_crash"
        elif wrapper_error or (returncode == 0 and measure and match is None):
            cause = "measurement"
        elif resource_error.search(output) or any(resource_error.search(item["message"]) for item in diagnostics):
            cause = "resource_denial"
        else:
            cause = "context"
        result.update(outcome="proof_error" if cause == "proof_error" else "inconclusive",
                      cause=cause, retryable=cause != "proof_error")
    return result


def evaluate(
    name: str,
    proof: str,
    mode: str = "fast",
    known: dict | None = None,
    lane: str = "model",
    request_class: str | None = None,
) -> dict:
    """Compile one proof. `probe` allows `sorry`, checks one version, never scores.

    `known` maps versions to compile results already obtained for this exact
    proof (e.g. the fast check), so a later full check only compiles the rest.
    `lane` "background" keeps harness-side checks off the model's Lean workers.
    """
    if mode not in ("fast", "full", "probe"):
        raise ValueError(text.render("messages/errors.mode_invalid"))
    from arena.scoring import local_proxy, metrics

    row = problem(name)
    probe = mode == "probe"
    try:
        length = validate_proof(row, proof, allow_sorry=probe)
    except ValueError as error:
        raise ProofValidityError(str(error)) from error
    targets = run_versions(row)
    request_class = request_class or "opportunistic"
    measured_on = targets[0]
    checked = targets
    compat = {}
    for version, commit in checked:
        if known and version in known:
            compat[version] = known[version]
            continue
        compat[version] = compile_version(
            row,
            proof,
            version,
            commit,
            measure=(version, commit) == measured_on and not probe,
            probe=probe,
            lane=lane,
            request_class=request_class,
        )
        if mode != "full" and not compat[version]["passed"]:
            break
    primary = compat[targets[0][0]]
    heartbeat = compat.get(measured_on[0], {}).get("heartbeats")
    proxy = None
    if mode == "full" and heartbeat is not None:
        proxy = local_proxy(name, length, heartbeat, compat)
    result = {
        "ok": True,
        "name": name,
        "mode": mode,
        "tokens": length,
        "reference_tokens": row["proof_length"],
        "compat": compat,
        "heartbeat": heartbeat,
        "measured_on": measured_on[0],
        "local_proxy": proxy,
        "score": None,
        "calibration": "pending official Arena worker comparison",  # log: internal record # not-model-facing
    }
    if probe:
        result["scored"] = False
        result["goals"] = primary.get("goals", [])
        result["contains_sorry"] = bool(re.search(r"\bsorry\b", proof))
    else:
        result["metrics"] = metrics(name, length, heartbeat, compat, mode, len(targets))
    return result
