"""Child Pi RPC framing. Stdout splits on LF only; stderr stays outside this reader."""

from __future__ import annotations

import json
from codecs import getincrementaldecoder
from pathlib import Path

WORKER_MODEL = "deepseek-v4.1-flash"
WORKER_TOOLS = ("compile", "goal", "search", "read", "scratch", "card", "ideas")
CARDS_TOOL = "patterns"  # added to the worker tools only in a run started with --cards
CODE_TOOL = "run"  # added to the worker tools only in a run started with --code-mode workers or all


class FrameReader:
    """One JSON value per LF-terminated record. U+2028 and U+2029 stay inside strings."""

    def __init__(self) -> None:
        self._decoder = getincrementaldecoder("utf-8")()
        self._pending = ""

    def feed(self, chunk: bytes) -> list[dict]:
        if not isinstance(chunk, bytes):
            raise TypeError("chunk")
        self._pending += self._decoder.decode(chunk)
        records = []
        while "\n" in self._pending:
            line, self._pending = self._pending.split("\n", 1)
            if line.endswith("\r"):
                line = line[:-1]
            if not line:
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("rpc record")
            records.append(record)
        return records


def cancel_lines(command_id: str) -> bytes:
    """Drop queued prompts, then abort the live turn. Exit is a separate process event."""
    records = (
        {"type": "clear_queue", "id": f"{command_id}:clear-queue"},
        {"type": "abort", "id": f"{command_id}:abort"},
    )
    return b"".join(
        (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode() for record in records
    )


def steer_line(command_id: str, message: str) -> bytes:
    """Pi 1.4.0 steer: the message enters after the worker's current assistant turn and its tool calls."""
    record = {"type": "steer", "id": command_id, "message": message}
    return (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def prompt_line(command_id: str, task: str, anchor: dict, packet: str | None = None) -> bytes:
    """Pi 1.3.0 prompt has no tools field. The allowlist is the process launch, not this record.

    A fresh worker session's first prompt carries its packet, which already holds the task."""
    message = (packet.rstrip() if packet else task) + "\n\n" + json.dumps({"anchor": anchor}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    record = {"type": "prompt", "id": command_id, "message": message}
    return (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def worker_launch(
    directory,
    *,
    run_id: str,
    worker_actor_id: str,
    worker_session_id: str,
    job_id: str,
    activation_id: str,
    anchor: dict,
    model: str = WORKER_MODEL,
    generation: str | None = None,
    island: bool = False,
) -> dict:
    """Fresh RPC launch. The adapter merges env overrides over os.environ to retain provider auth."""
    from arena.models import load, pi_json, pi_model, provider

    config = load()
    model_config = config["models"][model]
    run_config = json.loads((directory / "run-config.json").read_text())
    theorem = run_config.get("theorem")
    if not isinstance(theorem, str) or not theorem.strip():
        raise ValueError("worker launch requires a saved theorem")
    root = Path(__file__).resolve().parents[1]
    session_dir = directory / "sessions" / worker_session_id
    cards = bool(run_config.get("cards"))
    code_mode = run_config.get("code_mode") in ("workers", "all")
    tools = ",".join((*WORKER_TOOLS, *([CARDS_TOOL] if cards else []), *([CODE_TOOL] if code_mode else [])))
    return {
        "argv": [
            "pi",
            "--mode",
            "rpc",
            "--offline",
            "--approve",
            "--no-builtin-tools",
            "--no-context-files",
            "--no-extensions",
            "--no-skills",
            "--no-prompt-templates",
            "--extension",
            str(root / "packages/arena-pi/extensions/arena.ts"),
            "--tools",
            tools,
            "--model",
            pi_model(model, config),
            "--session-dir",
            str(session_dir),
            "--session-id",
            worker_session_id,
        ],
        "env": {
            **({"ARENA_GENERATION": generation} if generation is not None else {}),
            **({"ARENA_ISLAND": "1"} if island else {}),
            **({"ARENA_CARDS": "1"} if cards else {}),
            **({"ARENA_OPEN_TRACK": "1"} if run_config.get("open_track") else {}),
            **({"ARENA_CODE_MODE": "1"} if code_mode else {}),
            **({"ARENA_CODE_OPEN": "1"} if code_mode and run_config.get("code_open") else {}),
            "ARENA_RUN_ID": run_id,
            "ARENA_ACTOR_ID": worker_actor_id,
            "ARENA_SESSION_ID": worker_session_id,
            "ARENA_JOB_ID": job_id,
            "ARENA_ACTIVATION_ID": activation_id,
            "ARENA_RUN_DIR": str(directory),
            "ARENA_WORKER_THEOREM": theorem,
            "ARENA_MODEL": model,
            # The run's limit, as the orchestrator gets it (arena/cli/run.py): workers spend from the same run total.
            **({"ARENA_LIMIT_USD": str(run_config["limit_usd"])} if run_config.get("limit_usd") is not None else {}),
            "ARENA_PI_MODEL_ID": model_config.get("id", model),
            "ARENA_MODELS_JSON": pi_json(config),
            "ARENA_REQUEST_OUTPUT_TOKENS": str(model_config["request_output_tokens"]),
            "ARENA_STREAM_IDLE_S": str(config.get("stream_idle_s", 600)),
            "ARENA_BUDGET_REQUIRED": "1",
            "ARENA_AUTOCONTINUE": "0",
            "ARENA_BUDGET_REPORT_PATH": str(directory / "cost.json"),
            "ARENA_ANCHOR": json.dumps(anchor, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        },
        "model": model,
        "provider": provider(model, config),
        "session_dir": str(session_dir),
        "actor_id": worker_actor_id,
        "tools": tools.split(","),
    }
