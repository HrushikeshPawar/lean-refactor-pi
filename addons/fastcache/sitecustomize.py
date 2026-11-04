"""Add-on: per-process caches for arena tool calls. Loaded via PYTHONPATH=<this dir>.
Output-identical (verified by replay); only skips recomputing pure projections within one short-lived process.
Off unless ARENA_FAST_CACHE=1, so stray Python processes pay nothing."""
import os

if os.environ.get("ARENA_FAST_CACHE") == "1":
    try:
        import functools
        import json

        # 1. committed_operation_ids: re-parsed control.jsonl ~144x per call. Key on file size+mtime.
        #    Patched first, before modules bind it with `from arena.run_control import ...`.
        from arena import run_control as _rc

        _orig_ops, _ops_cache = _rc.committed_operation_ids, {}

        def committed_operation_ids(directory):
            try:
                st = os.stat(os.path.join(directory, "control.jsonl"))
            except OSError:
                return _orig_ops(directory)
            key = (str(directory), st.st_size, st.st_mtime_ns)
            if key not in _ops_cache:
                if len(_ops_cache) >= 8:
                    _ops_cache.clear()
                _ops_cache[key] = frozenset(_orig_ops(directory))
            return set(_ops_cache[key])

        _rc.committed_operation_ids = committed_operation_ids

        # 2. _visible_sorries: pure function of the proof text, called ~6000x per call.
        from arena import salvage as _sv

        #    SORRY_RE is \bsorry\b, so a text without the substring "sorry" can only give [] (skips ~60% of scans).
        _orig_vs = _sv._visible_sorries

        @functools.lru_cache(maxsize=4096)
        def _visible_sorries(proof):
            return _orig_vs(proof) if "sorry" in proof else []

        _sv._visible_sorries = _visible_sorries

        # 3. Graph.from_history: rebuilt ~19x per call from the same history.
        from arena import graph as _g

        _orig_fh, _fh_cache = _g.Graph.from_history.__func__, {}

        def from_history(cls, history, read_text, *, committed_operations=frozenset()):
            key = (len(history), json.dumps(history[-1], sort_keys=True, default=str) if history else "",
                   hash(frozenset(committed_operations)))
            hit = _fh_cache.get(key)
            if hit is None:
                if len(_fh_cache) >= 8:  # long-lived processes (campaign, background workers): history only grows
                    _fh_cache.clear()
                hit = _fh_cache[key] =_orig_fh(cls, history, read_text, committed_operations=committed_operations)
            return hit

        _g.Graph.from_history = classmethod(from_history)
    except Exception:  # never break a tool call because of the add-on
        pass
