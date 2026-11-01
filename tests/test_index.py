import json
import os
import signal
import time
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import engine, index, search
from tests.slow import slow

FIXTURES = Path(__file__).parent / "fixtures"
CORE_ROW = "Core.InitsUpdatesComm"
HIDDEN_ROW = {"name": "Fixture", "file_path": "Fixture.lean", "version_info": [{"v4.29.1": "fixture-commit"}]}


class IndexLoaderTests(unittest.TestCase):
    def test_build_log_appends_structured_events_beside_the_index(self):
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "index.sqlite"
            index._log_build(database, "lean_started", timeout_seconds=900)
            index._log_build(database, "build_failed", error="example")
            # build_index logs its whole result, which has its own "path" field.
            index._log_build(database, "build_finished", path=str(database), declarations=3)
            records = [json.loads(line) for line in database.with_suffix(".log.jsonl").read_text().splitlines()]
            self.assertEqual(
                [record["event"] for record in records], ["lean_started", "build_failed", "build_finished"]
            )
            self.assertEqual(records[0]["timeout_seconds"], 900)
            self.assertEqual(records[1]["error"], "example")
            self.assertEqual(records[2]["path"], str(database))

    def test_loader_builds_search_indexes_and_idf_from_jsonl(self):
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "index.sqlite"
            count = index.load_index(FIXTURES / "declaration_index.jsonl", database)
            with sqlite3.connect(database) as connection:
                self.assertEqual(count, 48)
                self.assertEqual(
                    connection.execute("SELECT name FROM declarations WHERE name = 'Nat.add_comm'").fetchone()[0],
                    "Nat.add_comm",
                )
                self.assertGreater(
                    connection.execute(
                        "SELECT count(*) FROM declarations JOIN component_grams USING (component_id) WHERE gram = 'add'"
                    ).fetchone()[0],
                    1,
                )
                self.assertIsNotNone(
                    connection.execute("SELECT idf FROM constants WHERE name = 'HAppend.hAppend'").fetchone()
                )

    def test_hidden_records_without_type_load_resolve_and_add_no_constants(self):
        records = [
            {"name": "Nat.add_comm", "kind": "theorem", "module": "Nat", "line": 1, "end_line": 2,
             "generated": False, "private": False, "type": "∀ a b, a + b = b + a", "head": "Eq",
             "consts": ["Eq", "HAdd.hAdd"]},
            {"name": "Nat.add_comm.proof_1", "kind": "theorem", "module": "Nat", "line": 3, "end_line": 4,
             "generated": True, "private": False, "type": None, "head": "", "consts": []},
            # A stale writer may still send constants for a hidden row; the loader drops them.
            {"name": "_private.Nat.0.helper", "kind": "def", "module": "Nat", "line": 5, "end_line": 5,
             "generated": False, "private": True, "type": None, "head": "Hidden.head", "consts": ["Hidden.c"]},
        ]  # fmt: skip
        with tempfile.TemporaryDirectory() as temporary:
            jsonl = Path(temporary) / "hidden.jsonl"
            jsonl.write_text("\n".join(json.dumps(record) for record in records) + "\n")
            database = Path(temporary) / "index.sqlite"
            self.assertEqual(index.load_index(jsonl, database), 3)
            with sqlite3.connect(database) as connection:
                row = connection.execute(
                    "SELECT type, head, consts, generated, line FROM declarations WHERE name = 'Nat.add_comm.proof_1'"
                ).fetchone()
                self.assertEqual(row, (None, "", "[]", 1, 3))
                constants = {name for (name,) in connection.execute("SELECT name FROM constants")}
                self.assertEqual(constants, {"Eq", "HAdd.hAdd"})
                linked = connection.execute("SELECT DISTINCT decl_id FROM decl_consts").fetchall()
                self.assertEqual(linked, [(1,)])
            connection = sqlite3.connect(database)
            connection.row_factory = sqlite3.Row
            with (
                patch.object(index, "index_path", return_value=database),
                patch.object(index, "open_index", return_value=connection),
                patch.object(engine, "problem", return_value=HIDDEN_ROW),
            ):
                names = search.search("Fixture", ["proof_1"], kind="name")
                self.assertEqual(names["queries"][0]["hits"], [])
            connection = sqlite3.connect(database)
            connection.row_factory = sqlite3.Row
            with (
                patch.object(index, "open_index", return_value=connection),
                patch.object(engine, "problem", return_value=HIDDEN_ROW),
            ):
                resolved = search.resolve_handle("Fixture", "decl:Nat.add_comm.proof_1")
            assert resolved is not None
            self.assertTrue(resolved["generated"])
            self.assertEqual((resolved["signature"], resolved["line"]), ("Nat.add_comm.proof_1", 3))

    def test_current_file_ranges_drop_only_the_inserted_wrapper_lines(self):
        with tempfile.TemporaryDirectory() as temporary:
            records = Path(temporary) / "ranges.jsonl"
            records.write_text(
                "\n".join(
                    json.dumps(record)
                    for record in (
                        {"module": "(this file)", "line": 110, "end_line": 111},
                        {"module": "Imported.Module", "line": 110, "end_line": 111},
                    )
                )
                + "\n"
            )
            index._restore_current_file_lines(records, insertion_line=10, shift=100)
            restored = [json.loads(line) for line in records.read_text().splitlines()]
            self.assertEqual((restored[0]["line"], restored[0]["end_line"]), (10, 11))
            self.assertEqual((restored[1]["line"], restored[1]["end_line"]), (110, 111))


class SharedIndexTests(unittest.TestCase):
    def test_import_only_headers_share_one_head_regardless_of_opens(self):
        a = "import Mathlib\nimport Aesop\n\nset_option maxHeartbeats 0\n\nopen Set Function\n\n"
        b = "import Mathlib\nimport Aesop\n\nset_option maxHeartbeats 0\n\n\nopen Filter Topology\n"
        self.assertIsNotNone(index.shared_head(a))
        self.assertEqual(index.shared_head(a), index.shared_head(b))

    def test_headers_with_declarations_or_scoped_opens_keep_their_own_index(self):
        self.assertIsNone(index.shared_head("import Mathlib\n\nlemma helper : True := trivial\n"))
        self.assertIsNone(index.shared_head("import Mathlib\nopen Set in\n"))
        self.assertIsNone(index.shared_head("namespace Foo\n"))

    def test_shards_partition_the_constant_list_and_one_shard_is_unchanged(self):
        source = f"x\n  {index.ROWS_LINE}\ny"
        self.assertEqual(index._shard_source(source, 0, 1), source)
        self.assertIn("% 4)).getD 0 == 2", index._shard_source(source, 2, 4))
        with self.assertRaises(RuntimeError):
            index._shard_source("no rows line", 0, 2)
        self.assertIn(index.ROWS_LINE, index.LEAN_FILE.read_text())

    def test_rebuild_clears_partial_files_a_killed_build_left(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "x.sqlite"
            stale = [path.with_suffix(".jsonl"), path.with_suffix(".sqlite.tmp"), Path(temporary) / "x.shard1of6.jsonl"]
            for item in stale:
                item.write_text("partial")
            index._clear_leftovers(path)
            self.assertFalse(any(item.exists() for item in stale))

    def test_interrupted_sharded_build_leaves_no_lean_process(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
            root = Path(temporary)
            pids = root / "pids"
            fake = root / "lean"
            fake.write_text(f"#!/bin/sh\necho $$ >> {pids}\nexec sleep 60\n")
            fake.chmod(0o755)
            built = {"text": "import X\n", "head": 9, "meta_lean": False, "path": root}
            row = {"name": "Fixture", "source": "t", "src": "s", "file_path": "Fixture.lean"}

            def interrupt(number, frame):
                raise KeyboardInterrupt

            old = signal.signal(signal.SIGALRM, interrupt)
            try:
                with (
                    patch.object(engine, "candidate_file", return_value=built),
                    patch.object(engine, "_lean_command", return_value=(str(fake), {})),
                    patch.object(engine, "_cold_admission"),
                    patch.object(engine, "RUNS_ROOT", root),
                    patch.object(index, "_log_build"),
                    patch.object(index.time, "sleep", lambda seconds, real=time.sleep: real(0.2)),
                ):
                    signal.setitimer(signal.ITIMER_REAL, 1.5)
                    with self.assertRaises(KeyboardInterrupt):
                        index._build(row, "Fixture", "v", "c", root / "x.sqlite", 3)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
                signal.signal(signal.SIGALRM, old)
            started = [int(line) for line in pids.read_text().split()]
            self.assertEqual(len(started), 3)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and any(Path(f"/proc/{pid}").exists() and "Z" not in Path(f"/proc/{pid}/stat").read_text().split(")")[-1][:3] for pid in started):
                time.sleep(0.05)
            for pid in started:
                alive = Path(f"/proc/{pid}/stat").exists() and Path(f"/proc/{pid}/stat").read_text().split(")")[-1].split()[0] != "Z"
                self.assertFalse(alive, f"lean shard {pid} survived")

    def test_shard_count_is_bounded_by_free_memory(self):
        free = index.SHARD_RESERVE_GB + 2 * index.SHARD_GB + 0.1
        with patch("arena.lean_session._available_gb", return_value=free):
            self.assertEqual(index.shard_count(6), 2)
        with patch("arena.lean_session._available_gb", return_value=100.0):
            self.assertEqual(index.shard_count(3), 3)


@slow
class LeanIndexTests(unittest.TestCase):
    def test_core_index_searches_imports_and_caches_the_second_build(self):
        result = index.build_index(CORE_ROW)
        self.assertGreater(result["declarations"], 10_000)
        with index.open_index(CORE_ROW) as connection:
            self.assertIsNotNone(
                connection.execute("SELECT 1 FROM declarations WHERE name = 'Nat.add_comm'").fetchone()
            )
            generated = connection.execute(
                "SELECT name FROM declarations WHERE generated = 1 AND name LIKE '%.casesOn' LIMIT 1"
            ).fetchone()
            self.assertIsNotNone(generated)
        names = search.search(CORE_ROW, ["Nat.add_comm", generated[0]], kind="name")
        hits = [hit["name"] for item in names["queries"] for hit in item["hits"]]
        self.assertIn("Nat.add_comm", hits)
        self.assertNotIn(generated[0], hits)
        source = engine.problem(CORE_ROW)["file_path"]
        self.assertTrue(source)
        text_result = search.search(CORE_ROW, ["theorem InitStatesEmpty"], kind="text")
        self.assertTrue(text_result["queries"][0]["hits"])
        self.assertTrue(any(hit["file"] == source for hit in text_result["queries"][0]["hits"]))
        cached = index.build_index(CORE_ROW)
        self.assertTrue(cached["cached"])
