"""The `arena-check` command line: operator checks that sit outside the harness."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from cyclopts import App, Parameter

from arena_check.check import CheckOptions
from arena_check.text import app as text_app

app = App(name="arena-check", help="Operator checks for the Lean Refactor Arena.", result_action="return_value")


@app.command()
def certify(
    rows: str | None = None,
    tolerance: float = 0.05,
    output: Path | None = None,
    json_output: Annotated[bool, Parameter(name="json")] = False,
    require_all: bool = False,
) -> int:
    from arena_check.certify import execute

    return execute(rows, tolerance, output, json_output, require_all)


@app.command()
def check(options: Annotated[CheckOptions, Parameter(name="*")]) -> int:
    from arena_check.check import execute

    return execute(options)


@app.command(name="eval")
def eval_(
    name: str,
    proof_file: Path,
    mode: Literal["fast", "full"] = "fast",
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    from arena_check.evaluate import execute

    return execute(name, proof_file, mode, json_output)


@app.command()
def smoke(*rows: str) -> int:
    from arena_check.smoke import execute

    return execute(list(rows))


app.command(text_app)


def main() -> None:
    app()
