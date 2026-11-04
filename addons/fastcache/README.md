# fastcache

Per-process caches for the `arena protocol` tool calls. Loaded as a `sitecustomize` module, so no harness file changes.

Each tool call is a short-lived Python process that recomputes the same pure data many times:
`committed_operation_ids` re-reads `control.jsonl` about 144 times, `Graph.from_history` rebuilds the graph
about 19 times and `_visible_sorries` scans proof texts about 6000 times. The add-on memoises the three
within one process. Tool output and every file a call writes stay identical.

Measured on a replay of 11 tool calls on two copies of the same run: 168.6 s without, 37.2 s with, same outputs
and run state. In the Nov 4 p18 runs the agents' Python tool time fell 2.2 to 3 times.

Use it on any `arena run` or `arena campaign` command:

```console
$ PYTHONPATH=addons/fastcache ARENA_FAST_CACHE=1 uv run arena campaign ...
```

Without `ARENA_FAST_CACHE=1` the module loads but does nothing. Any error inside it leaves the original functions in place.
