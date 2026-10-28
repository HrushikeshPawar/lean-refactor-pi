"""The ``arena-legacy-runs`` command line: summary and replay of run directories from before the v10 run schema."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter
from rich.console import Console

from arena_legacy_runs.adapters_v7_v8 import adapted

app = App(name="arena-legacy-runs", help="Read pre-v10 run directories.", result_action="return_value")


@app.command()
def summary(run_dir: Path, *, json_output: Annotated[bool, Parameter(name="json")] = False) -> int:
    """Print the run summary of an old run directory. Nothing is written into the run."""
    from arena_legacy_runs.summary import build_summary, render_text

    try:
        with adapted(run_dir) as directory:
            built = build_summary(directory)
    except (FileNotFoundError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(built, indent=2, ensure_ascii=False) if json_output else render_text(built), end="\n" if json_output else "")
    return 0


@app.command()
def replay(
    run: Path,
    *,
    turn: int | None = None,
    node: str | None = None,
    raw: bool = False,
    json_output: Annotated[bool, Parameter(name="json")] = False,
    render: str | None = None,
) -> int:
    """Show what one turn of a journaled run sent to the model."""
    if render is not None and render != "v7":
        print("replay --render accepts only: v7", file=sys.stderr)
        return 2
    if turn is not None and node is not None:
        print("replay accepts --turn or --node, not both", file=sys.stderr)
        return 2
    # --raw is the stored payload bytes. --render v7 rebuilds later surfaces, so the two views are not combined.
    if raw and render is not None:
        print("replay --raw is the exact payload and --render v7 is a re-render; pass only one", file=sys.stderr)
        return 2
    from arena.traces import JournalError
    from arena_legacy_runs.replay import (
        ReplayError,
        format_index,
        index_rows,
        load_run,
        node_turn,
        raw_payload,
        render_turn,
        rerender_v7,
    )

    overlay = ""
    try:
        with adapted(run) as directory:
            overlay = str(directory)
            loaded = load_run(overlay)
            if node is not None:
                number = node_turn(loaded, node)
            elif turn is not None:
                number = turn
            else:
                print(json.dumps({"turns": index_rows(loaded)}) if json_output else format_index(loaded))
                return 0
            if raw:
                data = raw_payload(loaded, number)
                if json_output:
                    body = data.decode()
                    print(json.dumps({"turn": number, "sections": [{"title": "Payload", "text": body}]}))
                else:
                    sys.stdout.buffer.write(data)
                return 0
            sections = rerender_v7(loaded, number) if render == "v7" else render_turn(loaded, number)
            if json_output:
                payload = {"turn": number, "sections": [{"title": title, "text": text} for title, text in sections]}
                print(json.dumps(payload))
                return 0
            from rich.panel import Panel
            from rich.text import Text

            console = Console(highlight=False)
            for title, text in sections:
                console.print(Panel(Text(text), title=Text(title)))
            return 0
    except (FileNotFoundError, ReplayError, JournalError) as error:
        print(str(error).replace(overlay, str(run)) if overlay else error, file=sys.stderr)
        return 1


def main() -> None:
    result = app(sys.argv[1:])
    sys.exit(result if isinstance(result, int) else 0)


if __name__ == "__main__":
    main()
