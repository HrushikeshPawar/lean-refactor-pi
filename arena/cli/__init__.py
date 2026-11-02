"""The ``arena`` command line and its command tree.

The command tree lives in ``arena.cli._tree`` and loads on first use. The per-call
``arena protocol`` path parses its plain arguments here and imports only the protocol module;
anything unusual (help, bad flags, bad numbers) goes through the full parser.
"""

import sys

_FLAGS = {"request-file": "request_file", "max-seconds": "max_seconds", "spent-usd": "spent_usd", "cap-usd": "cap_usd"}


def _protocol_options(argv: list[str]):
    """Return ProtocolOptions for a plain well-formed call, else None."""
    from pathlib import Path

    positional: list[str] = []
    values: dict[str, object] = {}
    i = 0
    while i < len(argv):
        token = argv[i]
        if token.startswith("--"):
            name, eq, value = token[2:].partition("=")
            field = _FLAGS.get(name)
            if field is None:
                return None
            if not eq:
                i += 1
                if i >= len(argv):
                    return None
                value = argv[i]
            try:
                values[field] = Path(value) if field == "request_file" else float(value)
            except ValueError:
                return None
        elif token.startswith("-"):
            return None
        else:
            positional.append(token)
        i += 1
    if len(positional) != 3:
        return None
    from arena.cli.protocol import ProtocolOptions

    return ProtocolOptions(*positional, **values)


def main() -> None:
    argv = sys.argv[1:]
    options = _protocol_options(argv[1:]) if argv[:1] == ["protocol"] else None
    if options is not None:
        from arena.cli.protocol import execute

        result = execute(options)
    else:
        from arena.cli._tree import app

        result = app(argv)
    sys.exit(result if isinstance(result, int) else 0)


def __getattr__(name: str):
    from importlib.util import find_spec

    if name.startswith("_") or find_spec(f"{__name__}.{name}") is not None:
        raise AttributeError(name)
    from arena.cli import _tree

    return getattr(_tree, name)
