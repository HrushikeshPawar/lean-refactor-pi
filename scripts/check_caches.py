"""Check that every run-start cache file a fresh run needs exists, per benchmark row. Never starts Lean.

Usage: uv run python scripts/check_caches.py [--list]
Keys are resolved with the real functions (arena.index.index_path, arena.context._cache/_module_salt) or
re-derived exactly as the code does (cited below). Exits 1 if anything is missing.
"""
import hashlib
import json
import sys
from pathlib import Path

from arena import context, engine, index
from arena.profile import MAX_DEPTH

CACHE = engine.RUNS_ROOT / "cache"
CACHES = ("index", "context", "profile", "floor")


def profile_path(row: dict, version: str, commit: str) -> Path:
    # Re-derived from arena/context.py:359-366 reference_profile (salt), using the real _cache and engine salt.
    salt = (
        (Path(context.__file__).with_name("lean") / "profile.lean").read_text()
        + row["src"]
        + str(MAX_DEPTH)
        + "profile-schema-v3-innermost-span-token-hotspots"
        + engine.module_wrapper_salt(row, version, commit)
    )
    return context._cache("profile", row["name"], commit, salt)


def context_path(row: dict, version: str, commit: str) -> Path:
    # Same key as arena/context.py:349 cached_context (and :293 lean_context).
    salt = context.LEAN_FILE.read_text() + row["src"] + context._module_salt(row, version, commit)
    return context._cache("context", row["name"], commit, salt)


def floor_ok(name: str, commit: str) -> bool:
    # arena/profile.py:609-617 cached_heartbeat_floor: key f"{name}@{commit}", needs a heartbeats value.
    path = CACHE / "floor.json"
    known = json.loads(path.read_text()) if path.exists() else {}
    return (known.get(f"{name}@{commit}") or {}).get("heartbeats") is not None


def main() -> int:
    show_list = "--list" in sys.argv
    rows = [json.loads(line) for line in engine.benchmark_path().read_text(encoding="utf-8").splitlines() if line.strip()]
    found: dict[str, list[Path]] = {kind: [] for kind in CACHES}
    missing: dict[str, list[str]] = {kind: [] for kind in CACHES}
    for row in rows:
        name = row["name"]
        status = {}
        try:
            version, commit = engine.measure_version(row)
            paths = {
                "index": index.index_path(name),  # arena/index.py:99, measure version, never runs Lean
                "context": context_path(row, version, commit),
                "profile": profile_path(row, version, commit),
            }
            for kind, path in paths.items():
                status[kind] = path is not None and path.is_file()
                if status[kind]:
                    found[kind].append(path)
            status["floor"] = floor_ok(name, commit)
        except (OSError, ValueError, KeyError) as error:  # unprovisioned workspace etc.
            print(f"{name}: ERROR {error}")
            status = {kind: False for kind in CACHES}
        for kind in CACHES:
            if not status[kind]:
                missing[kind].append(name)
        print(f"{name}: " + " ".join(f"{kind}={'ok' if status[kind] else 'MISSING'}" for kind in CACHES))
    print()
    for kind in CACHES:
        size = sum(path.stat().st_size for path in found[kind])
        print(f"{kind}: {len(rows) - len(missing[kind])}/{len(rows)} ok, {size / 1e6:.1f} MB, missing: {', '.join(missing[kind]) or '-'}")
    if show_list:
        print()
        for kind in CACHES:
            for path in sorted(found[kind]):
                print(path.relative_to(CACHE))
        if any(CACHE.joinpath("floor.json").exists() for _ in [0]):
            print("floor.json")
    return 1 if any(missing.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
