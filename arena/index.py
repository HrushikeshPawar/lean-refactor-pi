"""Build and open per-row declaration indexes without query-time Lean."""

from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from arena import engine

LEAN_FILE = Path(__file__).with_name("lean") / "index.lean"
INDEX_TIMEOUT = 1800
SCHEMA_VERSION = "declaration-index-v3"
# Names the harness inserts into the pinned project (arena/lean/index.lean, arena/lean/context.lean).
# `elab "arena_index"` also declares the parser `commandArena_index` in the row namespace.
HARNESS_NAME_PREFIXES = ("arenaGenerated", "arenaNumbered", "arenaIndexRun", "arena_index", "arena_moduleRanges", "commandArena_index")


def is_harness_name(name: str) -> bool:
    """True when any dotted component of a declaration name starts with a harness-generated prefix."""
    return any(part.startswith(HARNESS_NAME_PREFIXES) for part in name.split("."))


def _log_build(path: Path, event: str, /, **fields: object) -> None:
    """Append one durable stage event beside the generated index."""
    log_path = path.with_suffix(".log.jsonl")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"at": datetime.now(UTC).isoformat(), "event": event, **fields}
    with log_path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def _context(name: str, version: str | None = None) -> tuple[dict, str, str, str]:
    row = engine.problem(name)
    listed = engine.versions(row)
    if version is None:
        version, commit = engine.measure_version(row)
    else:
        match = next((pair for pair in listed if pair[0] == version), None)
        if match is None:
            raise ValueError(f"toolchain {version} is not listed for {name}")
        version, commit = match
    built = engine.candidate_file(row, row["src"], version, commit)
    index_source = LEAN_FILE.read_text()
    head = built["text"][: built["head"]]
    safe_version = re.sub(r"[^A-Za-z0-9_.-]", "_", version)
    folder = engine.RUNS_ROOT / "cache" / "index"
    shared = shared_head(head)
    if shared is not None:
        # Same workspace, version and imports give one environment: rows share one index.
        digest = hashlib.sha256((index_source + shared + SCHEMA_VERSION).encode()).hexdigest()[:12]
        safe_source = re.sub(r"[^A-Za-z0-9_.-]", "_", str(row.get("source") or "rows"))
        path = folder / f"shared-{safe_source}-{safe_version}-{commit[:12]}-{digest}.sqlite"
        # An index built per row before sharing existed stays valid until a shared one replaces it.
        legacy = _row_path(name, safe_version, commit, index_source, head, folder)
        if not path.is_file() and legacy.is_file():
            path = legacy
        return row, version, commit, str(path)
    return row, version, commit, str(_row_path(name, safe_version, commit, index_source, head, folder))


def _row_path(name: str, safe_version: str, commit: str, index_source: str, head: str, folder: Path) -> Path:
    digest = hashlib.sha256((index_source + head + SCHEMA_VERSION).encode()).hexdigest()[:12]
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    return folder / f"{safe_name}-{safe_version}-{commit[:12]}-{digest}.sqlite"


_PREAMBLE_LINE = re.compile(r"^(import\s+\S+|set_option\s.*|open\s.*|--.*|)$")


def shared_head(head: str) -> str | None:
    """The row-independent header (imports and options, no `open`) when `head` holds nothing else, else None.

    `open` lines only change how types print (`Set.range` becomes `range`); a head with declarations,
    namespaces or variables changes the environment itself and keeps its own per-row index.
    """
    lines = [line.strip() for line in head.splitlines()]
    if not all(_PREAMBLE_LINE.match(line) and not line.endswith(" in") for line in lines):
        return None
    kept = [line for line in lines if line and not line.startswith(("open ", "--"))]
    return "\n".join(kept) + "\n" if any(line.startswith("import ") for line in kept) else None


def _path(name: str, version: str | None = None) -> Path:
    return Path(_context(name, version)[3])


def index_path(name: str, version: str | None = None) -> Path | None:
    """Return the cache path if present; this function never invokes Lean."""
    try:
        path = _path(name, version)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None
    return path if path.is_file() else None


def open_index(name: str, version: str | None = None) -> sqlite3.Connection:
    path = index_path(name, version)
    if path is None:
        row = engine.problem(name)
        selected = version or engine.measure_version(row)[0]
        raise ValueError(f"declaration index missing for {name} {selected}; run: arena index build {name}")
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _trigrams(value: str) -> set[str]:
    padded = f"  {value.casefold()}  "
    return {padded[index : index + 3] for index in range(len(padded) - 2)}


def _restore_current_file_lines(jsonl_path: Path, insertion_line: int, shift: int) -> None:
    """Map current-file ranges back across the wrapper inserted before the target declaration."""
    remapped = []
    for raw in jsonl_path.read_text(encoding="utf-8").splitlines():
        record = json.loads(raw)
        if record.get("module") == "(this file)":
            for field in ("line", "end_line"):
                line = record.get(field)
                if line is not None and line >= insertion_line + shift:
                    record[field] = line - shift
        remapped.append(json.dumps(record, ensure_ascii=False))
    jsonl_path.write_text("\n".join(remapped) + "\n", encoding="utf-8")


_PRIVATE_NAME = re.compile(r"^_private\.(?:.+?\.)?0\.(.+)$")
def load_index(jsonl_path: Path, db_path: Path) -> int:
    """Load Lean JSONL into the same indexed SQLite schema used by production builds.

    Link tables hold integer ids only, keyed in their lookup direction: trigrams of each
    distinct folded last component (fuzzy name search) and declarations per constant (type search).
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    connection = sqlite3.connect(db_path)
    try:
        connection.executescript(
            """
            PRAGMA journal_mode = OFF;
            PRAGMA synchronous = OFF;
            CREATE TABLE components (
              id INTEGER PRIMARY KEY,
              folded_last TEXT NOT NULL UNIQUE,
              length INTEGER NOT NULL
            );
            CREATE TABLE declarations (
              id INTEGER PRIMARY KEY,
              name TEXT NOT NULL UNIQUE,
              folded_name TEXT NOT NULL,
              normalized_name TEXT NOT NULL,
              last_component TEXT NOT NULL,
              folded_last TEXT NOT NULL,
              component_id INTEGER NOT NULL REFERENCES components(id),
              kind TEXT NOT NULL,
              module TEXT NOT NULL,
              line INTEGER,
              end_line INTEGER,
              generated INTEGER NOT NULL,
              private INTEGER NOT NULL,
              type TEXT,
              head TEXT NOT NULL,
              consts TEXT NOT NULL
            );
            CREATE TABLE component_grams (
              gram TEXT NOT NULL,
              component_id INTEGER NOT NULL,
              PRIMARY KEY(gram, component_id)
            ) WITHOUT ROWID;
            CREATE TABLE constants (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, idf REAL NOT NULL);
            CREATE TABLE decl_consts (
              constant_id INTEGER NOT NULL,
              decl_id INTEGER NOT NULL,
              PRIMARY KEY(constant_id, decl_id)
            ) WITHOUT ROWID;
            """
        )
        components: dict[str, int] = {}
        documents: dict[str, set[int]] = {}
        count = 0
        # Lean stores a private declaration as `_private.<Module>.0.<name>`. When Lean resolves `<name>` to it from
        # the row's file (index.lean's `usable`), search shows it, and type terms naming it, by that name.
        usable_private: dict[str, str] = {}
        with jsonl_path.open(encoding="utf-8") as source:
            for raw in source:
                record = json.loads(raw)
                user = _PRIVATE_NAME.match(str(record["name"]))
                if user and record.get("usable"):
                    usable_private[str(record["name"])] = user.group(1)
        with jsonl_path.open(encoding="utf-8") as source:
            for raw in source:
                record = json.loads(raw)
                name = str(record["name"])
                last = name.rsplit(".", 1)[-1]
                folded_last = last.casefold()
                normalized = unicodedata.normalize("NFKC", name).casefold()
                generated = bool(record.get("generated", False))
                private = bool(record.get("private", False))
                if name in usable_private:
                    name, private = usable_private[name], False
                    last = name.rsplit(".", 1)[-1]
                    folded_last = last.casefold()
                    normalized = unicodedata.normalize("NFKC", name).casefold()
                    if connection.execute("SELECT 1 FROM declarations WHERE name = ?", (name,)).fetchone():
                        continue
                # Hidden rows are never search results, so they carry no type terms and add nothing to IDF.
                hidden = generated or private
                consts = [] if hidden else list(
                    dict.fromkeys(usable_private.get(str(value), str(value)) for value in record.get("consts") or [])
                )
                head = "" if hidden else str(record.get("head") or "")
                head = usable_private.get(head, head)
                component_id = components.get(folded_last)
                if component_id is None:
                    component_id = components[folded_last] = len(components) + 1
                    connection.execute(
                        "INSERT INTO components VALUES (?, ?, ?)", (component_id, folded_last, len(folded_last))
                    )
                    connection.executemany(
                        "INSERT INTO component_grams VALUES (?, ?)",
                        ((gram, component_id) for gram in _trigrams(folded_last)),
                    )
                # OR IGNORE: a public name already taken by a visible private one of the same name keeps the first.
                cursor = connection.execute(
                    "INSERT OR IGNORE INTO declarations VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        name,
                        name.casefold(),
                        normalized,
                        last,
                        folded_last,
                        component_id,
                        str(record["kind"]),
                        str(record["module"]),
                        record.get("line"),
                        record.get("end_line"),
                        int(generated),
                        int(private),
                        record.get("type"),
                        head,
                        json.dumps(consts, ensure_ascii=False),
                    ),
                )
                if not cursor.rowcount:
                    continue
                decl_id = cursor.lastrowid
                assert decl_id is not None
                for constant in set(consts) | ({head} if head else set()):
                    documents.setdefault(constant, set()).add(decl_id)
                count += 1
        total = max(count, 1)
        for constant_id, (constant, decl_ids) in enumerate(documents.items(), 1):
            connection.execute(
                "INSERT INTO constants VALUES (?, ?, ?)",
                (constant_id, constant, math.log((total + 1) / (len(decl_ids) + 0.5))),
            )
            connection.executemany(
                "INSERT INTO decl_consts VALUES (?, ?)", ((constant_id, decl_id) for decl_id in sorted(decl_ids))
            )
        connection.executescript(
            """
            CREATE INDEX declarations_folded_name ON declarations(folded_name);
            CREATE INDEX declarations_folded_last ON declarations(folded_last);
            CREATE INDEX declarations_component ON declarations(component_id);
            CREATE INDEX declarations_head ON declarations(head);
            CREATE INDEX declarations_last_component ON declarations(last_component);
            CREATE INDEX declarations_normalized_name ON declarations(normalized_name);
            CREATE INDEX components_length ON components(length);
            """
        )
        connection.commit()
        return count
    finally:
        connection.close()


SHARD_GB = 2.5  # planning size of one index process (Mathlib imports measure ~2.5 GB private; smaller projects <1 GB)
# Hyperthreads add little to the pretty-printer loop: 6 shards on 4 physical cores ran 1.8x faster than 1.
_PHYSICAL_CORES = max(1, (os.cpu_count() or 2) // 2)
SHARD_RESERVE_GB = 5.0
ROWS_LINE = "let rows := env.constants.map₁.toList ++ env.constants.map₂.toList"
# Every shard process of every index built in this process shares these slots.
_SHARD_SLOTS = threading.BoundedSemaphore(max(1, (os.cpu_count() or 2) - 1))


def shard_count(requested: int | None = None) -> int:
    """Index processes per build: `requested`, else `ARENA_INDEX_SHARDS`, else the physical core count; never more
    than free memory (above a 5 GB reserve) holds."""
    if requested is None and os.environ.get("ARENA_INDEX_SHARDS"):
        requested = int(os.environ["ARENA_INDEX_SHARDS"])
    wanted = max(1, requested if requested else _PHYSICAL_CORES)
    try:
        from arena.lean_session import _available_gb

        free = _available_gb()
    except ImportError:
        free = None
    if free is None:
        return wanted
    return max(1, min(wanted, int((free - SHARD_RESERVE_GB) // SHARD_GB)))


def _shard_source(source: str, shard: int, shards: int) -> str:
    """Restrict the metaprogram to the constants of modules whose index mod `shards` is `shard` (this file's own
    constants go to shard 0). Splitting by module, not by name hash, keeps each shard from reading the
    declaration ranges of every module, which is most of the single-process time."""
    if shards == 1:
        return source
    if ROWS_LINE not in source:
        raise RuntimeError("index.lean no longer holds the constant list line the shards split")
    # No `match` here: it would add a compiler-made constant to the index that the unsharded build lacks.
    keep = f"(fun item => ((env.getModuleIdxFor? item.1).map (fun idx => idx.toNat % {shards})).getD 0 == {shard})"
    return source.replace(ROWS_LINE, f"let rows := (env.constants.map₁.toList ++ env.constants.map₂.toList).filter {keep}")


def _shard_path(jsonl_path: Path, shard: int, shards: int) -> Path:
    return jsonl_path if shards == 1 else jsonl_path.with_suffix(f".shard{shard}of{shards}.jsonl")


def _clear_leftovers(path: Path) -> None:
    """A killed build leaves partial `.jsonl`, shard and `.sqlite.tmp` files; a rebuild starts without them."""
    jsonl_path = path.with_suffix(".jsonl")
    for stale in (jsonl_path, path.with_suffix(".sqlite.tmp"), *path.parent.glob(f"{jsonl_path.stem}.shard*.jsonl")):
        stale.unlink(missing_ok=True)


def _cached(path: Path) -> dict:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        declarations = connection.execute("SELECT count(*) FROM declarations").fetchone()[0]
    finally:
        connection.close()
    result = {"path": str(path), "declarations": declarations, "bytes": path.stat().st_size, "seconds": 0.0, "cached": True}
    _log_build(path, "cache_hit", declarations=declarations, bytes=result["bytes"])
    return result


def build_index(name: str, version: str | None = None, shards: int | None = None) -> dict:
    """Build the selected row/toolchain index once; all later queries use only SQLite.

    Rows whose header is only imports and options share one index (see `shared_head`). The Lean pass runs
    as `shards` parallel processes over disjoint constants; their JSONL is merged before the SQLite load.
    """
    row, version, commit, raw_path = _context(name, version)
    path = Path(raw_path)
    if path.is_file():
        return _cached(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # One builder per index across threads and processes: rows sharing an index wait for it, then hit the cache.
    with path.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.is_file():
            return _cached(path)
        return _build(row, name, version, commit, path, shard_count(shards))


def _type_cache_dir(row: dict, version: str, commit: str, index_source: str) -> Path:
    """Printed types of imported declarations, shared by every row of one workspace, toolchain and indexer."""
    digest = hashlib.sha256((index_source + SCHEMA_VERSION).encode()).hexdigest()[:12]
    safe_source = re.sub(r"[^A-Za-z0-9_.-]", "_", str(row.get("source") or "rows"))
    safe_version = re.sub(r"[^A-Za-z0-9_.-]", "_", version)
    return engine.RUNS_ROOT / "cache" / "index-types" / f"{safe_source}-{safe_version}-{commit[:12]}-{digest}"


def _load_type_cache(folder: Path) -> dict[str, dict]:
    cache: dict[str, dict] = {}
    for part in sorted(folder.glob("part-*.jsonl")):
        with part.open(encoding="utf-8") as source:
            for raw in source:
                record = json.loads(raw)
                cache[record["name"]] = record
    return cache


def _fill_from_type_cache(jsonl_path: Path, cache: dict[str, dict], folder: Path) -> tuple[int, int]:
    """Fill the records Lean skipped from the cache; add this row's newly printed imported types to it."""
    filled = added = 0
    out: list[str] = []
    fresh: list[str] = []
    with jsonl_path.open(encoding="utf-8") as source:
        for raw in source:
            record = json.loads(raw)
            if record.pop("cached", False):
                hit = cache.get(record["name"])
                if hit is None:
                    raise RuntimeError(f"type cache lost {record['name']}")
                record.update(type=hit["type"], head=hit["head"], consts=hit["consts"])
                filled += 1
            elif record.get("type") is not None and record.get("module") != "(this file)" and record["name"] not in cache:
                fresh.append(json.dumps({key: record[key] for key in ("name", "type", "head", "consts")}, ensure_ascii=False))
                added += 1
            out.append(json.dumps(record, ensure_ascii=False))
    jsonl_path.write_text("\n".join(out) + "\n", encoding="utf-8")
    if fresh:
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / f"part-{os.getpid()}-{time.time_ns()}.jsonl"
        temporary = part.with_suffix(".tmp")
        temporary.write_text("\n".join(fresh) + "\n", encoding="utf-8")
        temporary.replace(part)  # a reader never sees half a part
    return filled, added


def _build(row: dict, name: str, version: str, commit: str, path: Path, shards: int) -> dict:
    started = time.monotonic()
    _log_build(path, "build_started", row=name, version=version, commit=commit, shards=shards)
    _clear_leftovers(path)
    jsonl_path = path.with_suffix(".jsonl")
    database_path = path.with_suffix(".sqlite.tmp")
    index_source = LEAN_FILE.read_text()
    # A row file may `open Set Multiset`, where a bare `range` pattern is ambiguous; rename the local.
    # Done here, not in index.lean, so cached indexes (keyed by index.lean's text) stay valid.
    renamed = re.sub(r"(?<![.\w])range(?!\w)", "arenaRange", index_source)
    type_folder = _type_cache_dir(row, version, commit, index_source)
    type_cache = _load_type_cache(type_folder)
    cached_names_path = path.with_suffix(".cached-names.txt")
    cached_names_path.write_text("\n".join(type_cache) + "\n", encoding="utf-8")
    renamed = renamed.replace("@@CACHED_PATH@@", json.dumps(str(cached_names_path)))
    built = engine.candidate_file(row, row["src"], version, commit)
    full_head = built["text"][: built["head"]]
    head = shared_head(full_head)
    # A shared index is built from the bare header and carries no per-row text after it.
    tail = "" if head is not None else built["text"][built["head"] :]
    head = full_head if head is None else head
    insertion_line = head.count("\n") + 1
    line_shift = renamed.count("\n") + 1
    meta_lean = built["meta_lean"]

    def shard_text(shard: int) -> str:
        inserted = _shard_source(renamed.replace("@@INDEX_PATH@@", json.dumps(str(_shard_path(jsonl_path, shard, shards)))), shard, shards)
        if meta_lean:
            # Module files cannot see Lean names publicly: run the index as a meta def via #eval instead of `elab`.
            # `private` keeps the helpers out of public signatures when the file is inside a `public section`.
            inserted = (
                inserted.replace('elab "arena_index" : command => do', "meta def arenaIndexRun : CommandElabM Unit := do")
                .replace("\narena_index\n", "\n#eval arenaIndexRun\n")
                .replace("\nmeta ", "\nprivate meta ")
            )
        return head + inserted + "\n" + tail

    owner = object()

    def run_shard(shard: int) -> None:
        with _SHARD_SLOTS, engine.force_cold(), engine.own_children(owner):
            ran = engine.run_lean(
                row,
                built["path"],
                shard_text(shard),
                timeout=INDEX_TIMEOUT,
                prefix_end=len(head),
                request_class="index",
            )
        if ran is None:
            raise RuntimeError(f"Lean declaration index timed out after {INDEX_TIMEOUT}s")
        returncode, output = ran
        _log_build(path, "lean_finished", shard=shard, returncode=returncode, output_tail=output[-2000:])
        if returncode:
            raise RuntimeError(output[-4000:] or f"Lean exited with status {returncode}")
        if not _shard_path(jsonl_path, shard, shards).is_file():
            raise RuntimeError("Lean completed without writing the declaration index")

    try:
        _log_build(path, "lean_started", timeout_seconds=INDEX_TIMEOUT, shards=shards)
        pool = ThreadPoolExecutor(max_workers=shards)
        try:
            futures = []
            for shard in range(shards):
                futures.append(pool.submit(run_shard, shard))
                time.sleep(2.0 if shards > 1 else 0)  # the machine's loader admission reads memory before each process grows
            for future in futures:
                future.result()
        except BaseException:
            # Interrupt or a failed shard: no sibling `lean` may outlive the build, and the pool must not wait on them.
            engine.kill_owned_children(owner)
            pool.shutdown(wait=False, cancel_futures=True)
            raise
        else:
            pool.shutdown()
        if shards > 1:
            with jsonl_path.open("wb") as merged:
                for shard in range(shards):
                    with _shard_path(jsonl_path, shard, shards).open("rb") as part:
                        shutil.copyfileobj(part, merged)
        _log_build(path, "sqlite_load_started", jsonl_bytes=jsonl_path.stat().st_size)
        _restore_current_file_lines(jsonl_path, insertion_line, line_shift)
        filled, added = _fill_from_type_cache(jsonl_path, type_cache, type_folder)
        _log_build(path, "type_cache", reused=filled, added=added)
        declarations = load_index(jsonl_path, database_path)
        database_path.replace(path)
        _log_build(path, "sqlite_load_finished", declarations=declarations, bytes=path.stat().st_size)
    except Exception as error:
        _log_build(path, "build_failed", error=str(error), seconds=round(time.monotonic() - started, 3))
        database_path.unlink(missing_ok=True)
        raise
    finally:
        _clear_leftovers(path)
        cached_names_path.unlink(missing_ok=True)
    result = {
        "path": str(path),
        "declarations": declarations,
        "bytes": path.stat().st_size,
        "seconds": round(time.monotonic() - started, 3),
        "cached": False,
    }
    _log_build(path, "build_finished", **result)
    return result
