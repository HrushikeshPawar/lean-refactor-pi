"""The trace journal Pi writes (`trace-journal.jsonl`): delta restore, reading, and the tool-call identity.

The journal stores request and wire payloads as deltas; `read_journal` restores them. Tracing
backends (an addon's Pi extension) read the journal; nothing here talks to one.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


class JournalError(ValueError):
    """A delta row that cannot be restored: its base is missing or the restored bytes fail their hash."""


def call_context() -> dict:
    """Identity of the Pi tool call that spawned this process, taken from the environment.

    The extension sets `ARENA_TOOL_CALL_ID`, `ARENA_REQUEST_ID` and `ARENA_TURN` only around a tool
    execution. An unset or empty variable is left out. `turn` is an int.
    """
    found = {}
    tool_call = os.environ.get("ARENA_TOOL_CALL_ID")
    request = os.environ.get("ARENA_REQUEST_ID")
    turn = os.environ.get("ARENA_TURN")
    if tool_call:
        found["tool_call_id"] = tool_call
    if request:
        found["request_id"] = request
    if turn and turn.isdecimal():
        found["turn"] = int(turn)
    return found


def _restore(base: bytes | None, row: dict, middle: str, prefix_key: str, suffix_key: str) -> bytes:
    if base is None:
        raise JournalError(f"{row.get('kind')} {row.get('id')} is a delta with no earlier row to apply it to")
    suffix = row[suffix_key]
    return base[: row[prefix_key]] + middle.encode() + (base[len(base) - suffix :] if suffix else b"")


_HOOK_CHAINS = 16


def _restore_hook(hooks: list[bytes], row: dict) -> bytes:
    """Full post-hook payload of a request row; `hooks` holds the latest payload of each delta chain.

    Every Pi session (orchestrator, workers) keeps its own chain, and rows carry no session key, so a delta
    is applied to the chain head whose result matches the row's sha256, trying the most recent head first.
    """
    if row["post_hook_encoding"] != "delta":
        data = row["post_hook"].encode()
        base = None
    else:
        for base in reversed(hooks):
            data = _restore(base, row, row["post_hook"], "post_hook_prefix", "post_hook_suffix")
            if hashlib.sha256(data).hexdigest() == row.get("post_hook_sha256"):
                break
        else:
            raise JournalError(f"post-hook payload of {row.get('id')} does not match its sha256")
    if hashlib.sha256(data).hexdigest() != row.get("post_hook_sha256"):
        raise JournalError(f"post-hook payload of {row.get('id')} does not match its sha256")
    if base is not None:
        hooks.remove(base)
    hooks.append(data)
    del hooks[:-_HOOK_CHAINS]
    return data


def expand_journal(rows: list[dict]) -> list[dict]:
    """Rows with their full `body` (wire) and `post_hook` (request) restored.

    The Pi extension stores both as a delta against the previous row of the same kind (journal.ts), with a
    keyframe first and every few rows. Rows without an encoding field are returned as they are, so older
    journals and hand-built rows pass through. The full-bytes sha256 on each row is checked.
    """
    out, wire, hooks = [], None, []
    for row in rows:
        if row.get("kind") == "wire" and isinstance(row.get("body"), str):
            data = (
                _restore(wire, row, row["body"], "prefix", "suffix")
                if row.get("encoding") == "delta"
                else row["body"].encode()
            )
            if row.get("sha256") and hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise JournalError(f"wire body of {row.get('id')} does not match its sha256")
            wire = data
            row = {key: value for key, value in row.items() if key not in ("encoding", "prefix", "suffix")} | {
                "body": data.decode()
            }
        elif row.get("kind") == "request" and row.get("post_hook_encoding"):
            data = _restore_hook(hooks, row)
            row = {key: value for key, value in row.items() if not key.startswith("post_hook_")} | {
                "post_hook": json.loads(data)
            }
        out.append(row)
    return out


def post_hook_bytes(stored_rows: list[dict]) -> dict[str, bytes]:
    """Original post-hook payload bytes keyed by request id.

    Walks unexpanded rows the same way `expand_journal` restores a request. The bytes are the payload
    that was hashed, with no extra newline. `expand_journal` itself still returns the parsed object.
    """
    found: dict[str, bytes] = {}
    hooks: list[bytes] = []
    for row in stored_rows:
        if (
            row.get("kind") != "request"
            or not row.get("post_hook_encoding")
            or not isinstance(row.get("post_hook"), str)
        ):
            continue
        data = _restore_hook(hooks, row)
        if isinstance(row.get("id"), str):
            found[row["id"]] = data
    return found


def read_journal(path: Path) -> list[dict]:
    """The whole trace journal with payloads restored; empty when there is none."""
    if not path.exists():
        return []
    return expand_journal([json.loads(line) for line in path.read_text().splitlines() if line])
