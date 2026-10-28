"""The `arena-hybrids` command line: submissions with cross-run hybrids and the diff against an earlier one."""

from __future__ import annotations

import json
import sys
from typing import Annotated

from cyclopts import App, Parameter

app = App(
    name="arena-hybrids",
    help="Cross-run hybrids and the diff against an earlier submission.",
    result_action="return_value",
)


@app.command()
def submit(
    *,
    name: str,
    runs: Annotated[list[str], Parameter(name="runs", consume_multiple=True, negative=())],
    previous: str | None = None,
    max_cold: int = 5,
    hybrids: bool = True,
    max_hybrids: int = 20,
    ceiling_usd: float = 3.0,
    discover: bool = False,
    archive: bool = False,
    overwrite: bool = False,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    """Prepare a submission under `runs/submission/<name>/` with cross-run step hybrids.

    Same files and gates as `arena submit`. Hybrids are on by default; `--no-hybrids` keeps one
    run's proof per row. `--previous` names an earlier submission: rows no named run verified
    carry its proof, and `diff.md` lists rows that got worse. Nothing here contacts a network service.
    """
    from rich.console import Console

    from arena.submit import SubmitError
    from arena_hybrids.submit import build_hybrid_submission

    console = Console(stderr=True)

    def on_progress(event: dict) -> None:
        if event.get("phase") == "cold":
            console.print(f"{event.get('row')}: cold-checking {event.get('candidate')}")
        elif event.get("phase") == "fail":
            console.print(
                f"[red]{event.get('row')} {event.get('candidate')}: {'; '.join(event.get('reasons') or [])}[/red]"
            )

    try:
        result = build_hybrid_submission(
            name,
            runs,
            previous=previous,
            hybrids=hybrids,
            max_hybrids=max_hybrids,
            max_cold=max_cold,
            ceiling_usd=ceiling_usd,
            discover=discover,
            archive=archive,
            overwrite=overwrite,
            progress=on_progress,
        )
    except SubmitError as error:
        print(f"submit: {error}", file=sys.stderr)
        return 2
    worse = _worse(result.directory) if result.code == 0 else []
    if json_output:
        print(
            json.dumps(
                {
                    "code": result.code,
                    "directory": str(result.directory),
                    "worse": worse,
                    "missing": result.missing,
                    "blocked": result.blocked,
                },
                ensure_ascii=False,
            )
        )
    elif result.code == 0:
        print(result.directory)
        if previous is not None:
            for row in worse:
                console.print(f"[red]{row} got worse[/red]")
            print(f"{len(worse)} row(s) got worse")
    else:
        print(f"blocked: {result.directory / 'blocked.json'}", file=sys.stderr)
    return result.code


def _worse(directory) -> list[str]:
    return json.loads((directory / "diff.json").read_text(encoding="utf-8"))["worse"]


def main() -> None:
    result = app(sys.argv[1:])
    sys.exit(result if isinstance(result, int) else 0)
