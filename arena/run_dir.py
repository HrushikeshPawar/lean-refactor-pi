"""The run directory's schema stamp: `run-config.json` says which layout a run was written in."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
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
    worker_thinking: str = ""
    cards: bool = False
    code_mode: str = "off"
    all_toolchains: bool = False
    skill: dict | None = None
    code: dict | None = None


@dataclass(frozen=True)
class Identity:
    actor: str
    session: str
    job: str
    activation: str
    generation: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> Identity:
        """The one reader of the ARENA_* identity variables. The launcher must set the actor."""
        actor = env.get("ARENA_ACTOR_ID")
        if not actor:
            raise ValueError("ARENA_ACTOR_ID is not set: the launcher must name the actor")
        return cls(
            actor=actor,
            session=env.get("ARENA_SESSION_ID", ""),
            job=env.get("ARENA_JOB_ID", ""),
            activation=env.get("ARENA_ACTIVATION_ID", ""),
            generation=env.get("ARENA_GENERATION", ""),
        )

    def to_env(self) -> dict[str, str]:
        """The variables a launcher sets for a child process; an empty generation is left unset."""
        return {
            "ARENA_ACTOR_ID": self.actor,
            "ARENA_SESSION_ID": self.session,
            "ARENA_JOB_ID": self.job,
            "ARENA_ACTIVATION_ID": self.activation,
            **({"ARENA_GENERATION": self.generation} if self.generation else {}),
        }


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
