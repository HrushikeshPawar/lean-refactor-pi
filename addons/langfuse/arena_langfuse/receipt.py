"""The preflight receipt: proof that a traced run joined Langfuse for each model."""

from __future__ import annotations

import json
import os
from pathlib import Path

from arena.engine import RUNS_ROOT
from arena_langfuse.plugin import PATCH_SHA256, plugin_problems


def receipt_path() -> Path:
    override = os.environ.get("ARENA_PREFLIGHT_RECEIPT")
    if override:
        return Path(override)
    return RUNS_ROOT / "pi-budget" / "preflight.json"


def write_receipt(receipt: dict, path: Path | None = None) -> None:
    target = path or receipt_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(receipt, indent=2) + "\n").encode()
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    os.chmod(target, 0o600)


def preflight_block(models: list[str]) -> str | None:
    """Why a paid matrix must not start, or None when the receipt covers every model."""
    path = receipt_path()
    if not path.is_file():
        return f"paid matrix needs a passing preflight receipt at {path}"
    try:
        receipt = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        return f"preflight receipt is unreadable ({type(error).__name__})"
    if receipt.get("status") != "pass":
        return "preflight receipt did not pass"
    if receipt.get("patch_sha256") != PATCH_SHA256:
        return "preflight receipt patch hash does not match the vendored plugin patch"
    covered = receipt.get("models") or {}
    missing = [model for model in dict.fromkeys(models) if not (covered.get(model) or {}).get("trace_ids")]
    if missing:
        return f"preflight receipt has no passing trace for {', '.join(missing)}"
    problems = plugin_problems()
    if problems:
        return "; ".join(problems)
    return None
