"""`arena-dashboard`: serve a run's ledger as a live web page (graph + dashboard), or export a static graph."""

from __future__ import annotations

import sys
from pathlib import Path

from cyclopts import App

app = App(name="arena-dashboard", help=__doc__)


def _run_id(run_dir: Path) -> str | None:
    from arena.campaign import run_dir as locate

    run_id = run_dir.resolve().name
    if not (run_dir.is_dir() and locate(run_id).resolve() == run_dir.resolve()):
        return None
    return run_id


@app.default
def one_run(run_dir: Path, port: int = 8765, no_langfuse: bool = False, langfuse_ttl: float = 45.0) -> int:
    """Serve one run directory (runs/pi-budget/<run>) on http://127.0.0.1:PORT."""
    from arena_dashboard.serve import execute

    run_id = _run_id(run_dir)
    if run_id is None:
        print(f"error: {run_dir} is not a run directory under the arena runs root", flush=True)
        return 2
    return execute([run_id], None, port, no_langfuse, langfuse_ttl)


@app.command
def serve(
    *run_ids: str,
    match: str | None = None,
    port: int = 8765,
    no_langfuse: bool = False,
    langfuse_ttl: float = 45.0,
) -> int:
    """Serve several runs as a hub: run IDs, or `--match` with a glob re-scanned on every request."""
    from arena_dashboard.serve import execute

    return execute(list(run_ids), match, port, no_langfuse, langfuse_ttl)


@app.command
def graph_export(run_id: str, output: Path | None = None) -> int:
    """Write one self-contained HTML snapshot of a run's candidate graph."""
    from arena_dashboard.graph import execute

    return execute(run_id, output)


def main() -> None:
    result = app(sys.argv[1:])
    sys.exit(result if isinstance(result, int) else 0)
