"""Capture the goal state before each top-level proof step."""

from __future__ import annotations

import json
import re
from pathlib import Path

from arena.engine import (
    _HEADER,
    candidate_file,
    is_private_row,
    measure_version,
    problem,
    run_lean,
)
from arena import text as agent_text
from arena.engine import _HEARTBEAT_LIMIT, candidate_heartbeat_cap
from arena.steps import split_steps

LEAN_FILE = Path(__file__).with_name("lean") / "steps.lean"
STEP_TIMEOUT = 60
_RECORD = re.compile(r"^ARENA_STEPS (\{.*\})$", re.M)


def _lean_name(name: str) -> str:
    result = "Lean.Name.anonymous"
    for part in name.split("."):
        result = f"Lean.Name.str ({result}) {json.dumps(part)}"
    return result


def parse_step_goals(output: str, proof: str, shift: int = 0, start_line: int = 1) -> list[dict]:
    """Map wrapper records to proof steps and carry each state to the preceding step."""
    records: dict[int, str | None] = {}
    for raw in _RECORD.findall(output):
        record = json.loads(raw)
        proof_line = record["line"] - shift - start_line + 1
        text = record.get("text", "").strip() or None
        records[proof_line] = text

    steps = split_steps(proof)
    before = [records.get(step.first_line) for step in steps]
    return [
        {
            "id": step.id,
            "before": before[index],
            "after": before[index + 1] if index + 1 < len(steps) else None,
        }
        for index, step in enumerate(steps)
    ]


def proof_warnings(output: str, start_line: int) -> list[dict]:
    """Warnings Lean printed for the proof in `output`: `{proof_line, message}`, the allowed-sorry warning left out."""
    found = []
    for line in output.splitlines():
        match = _HEADER.match(line)
        if match and match["severity"] == "warning" and not ("declaration uses" in line and "sorry" in line):
            found.append({"proof_line": int(match["line"]) - start_line + 1, "message": match["rest"].strip()})
    return found


def step_goals(
    name: str, proof: str, lane: str = "background", warnings: list | None = None, reference: bool = False
) -> list[dict]:
    """Run the per-step goal wrapper in the requested Lean lane. Lean's warnings for the proof are appended to
    `warnings` when a list is given. A candidate runs under the row's heartbeat cap; the reference runs unlimited."""
    row = problem(name)
    version, commit = measure_version(row)
    source = LEAN_FILE.read_text()
    cap = 0 if reference else candidate_heartbeat_cap(row)
    inserted = source.replace("@@TARGET@@", _lean_name(name)).replace("@@HEARTBEATS@@", str(cap))
    built = candidate_file(row, proof, version, commit)
    head = built["text"][: built["head"]]
    if built["meta_lean"] or is_private_row(row):
        # Module files make declarations private by default: find the target under its private name too.
        inserted = inserted.replace(
            "  match (← getEnv).find? targetName with",
            "  let env ← getEnv\n"
            "  let targetName := if env.contains targetName then targetName else Lean.mkPrivateName env targetName\n"
            "  match env.find? targetName with",
            1,
        )
    text = head + inserted + built["text"][built["head"] :]
    result = run_lean(
        row,
        built["path"],
        text,
        timeout=STEP_TIMEOUT,
        prefix_end=len(head),
        lane=lane,
        request_class="opportunistic",
    )
    if result is None:
        raise ValueError("step-goal Lean job timed out")
    returncode, output = result
    if _HEARTBEAT_LIMIT.search(output):
        raise ValueError(agent_text.render("messages/errors.over_computation_limit"))
    if returncode != 0:
        detail = next((line.strip() for line in output.splitlines() if "error" in line.lower()), "Lean failed")
        raise ValueError(f"step-goal Lean job failed: {detail[:200]}")
    if warnings is not None:
        warnings.extend(proof_warnings(output, built["start_line"] + inserted.count("\n")))
    return parse_step_goals(output, proof, inserted.count("\n"), built["start_line"])
