"""`arena-langfuse`: preflight a Langfuse-traced run, and check or patch the Pi plugin."""

from __future__ import annotations

from typing import Annotated

from cyclopts import App, Parameter

app = App(name="arena-langfuse", help=__doc__)


@app.command
def preflight(
    theorem: str = "Core.InitsUpdatesComm",
    profiles: str | None = None,
    json_output: Annotated[bool, Parameter(name="json")] = False,
) -> int:
    """One real traced request per profile's orchestrator model, read back from Langfuse; writes the receipt."""
    from arena_langfuse.preflight import execute

    return execute(theorem, profiles, json_output)


@app.command
def plugin(apply: bool = False) -> int:
    """Check the installed Langfuse Pi plugin against the vendored patch; `--apply` patches an unpatched 0.1.2."""
    from arena_langfuse import plugin as plugin_check

    if apply:
        print(plugin_check.apply_plugin())
    problems = plugin_check.plugin_problems()
    print("\n".join(problems) or "patched plugin matches")
    return 1 if problems else 0


def main() -> None:
    app()
