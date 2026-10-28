"""The run directory's schema stamp: `run-config.json` says which layout a run was written in."""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from pathlib import Path

RUN_SCHEMA = "v10"


class RunSchemaError(Exception):
    """The run directory is not a run of this schema."""


@dataclass(frozen=True)
class RunConfig:
    """What `run-config.json` carries."""

    run_schema: str
    theorem: str = ""
    profile: str = ""
    model: str = ""
    pi_model: str = ""
    limit_usd: float | None = None
    packet_sha256: str = ""
    thinking: str = ""
    worker_model: str = ""
    cards: bool = False
    code_mode: str = "off"
    skill: dict | None = None
    code: dict | None = None


@dataclass(frozen=True)
class Identity:
    actor: str
    session: str
    job: str
    activation: str
    generation: str


def open_run(path: Path) -> RunConfig:
    """Read the run's config; refuse a directory that is not stamped with the current schema."""
    config_path = Path(path) / "run-config.json"
    try:
        data = json.loads(config_path.read_text())
    except (OSError, ValueError) as error:
        raise RunSchemaError(
            f"{config_path}: run-config.json is unreadable or corrupt ({error}); expected run_schema {RUN_SCHEMA!r}"
        ) from error
    found = data.get("run_schema") if isinstance(data, dict) else None
    if found != RUN_SCHEMA:
        raise RunSchemaError(f"{config_path}: found run_schema {found!r}, expected {RUN_SCHEMA!r}")
    names = {field.name for field in fields(RunConfig)}
    return RunConfig(**{key: value for key, value in data.items() if key in names})
