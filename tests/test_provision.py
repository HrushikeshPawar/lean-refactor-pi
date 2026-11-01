import importlib
import io
import json
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from arena.cli import provision_view
from arena.cli.provision import ProvisionOptions
from arena.engine import ROOT

provision_module = importlib.import_module("arena.cli.provision")


class IndexProvisionTests(unittest.TestCase):
    def test_index_failure_sets_nonzero_after_provision_and_keeps_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            worktree = Path(temporary) / "provisioned"
            step = {
                "version": "v4.29.1",
                "commit": "fixture-commit",
                "worktree": ROOT / "workspaces" / "fixture-v4.29.1",
                "repo": ROOT / "workspaces" / "fixture-repo",
                "module": "Fixture.Target",
                "url": "fixture",
            }
            output = io.StringIO()

            def provision(_step, _log, _timeout, _minimal, _fallback):
                worktree.mkdir()

            with (
                patch(
                    "arena.cli.provision.row_for",
                    return_value={
                        "name": "Fixture.Target",
                        "source": "fixture",
                        "version_info": [{"v4.29.1": "fixture-commit"}],
                    },
                ),
                patch("arena.cli.provision.plan", return_value=[step]),
                patch("arena.cli.provision.provision", side_effect=provision),
                patch("arena.cli.provision.LOGS", Path(temporary) / "logs"),
                patch("arena.index.build_index", side_effect=RuntimeError("fixture index failure")),
                redirect_stdout(output),
                redirect_stderr(output),
            ):
                result = provision_module._execute(ProvisionOptions(row="Fixture.Target"))

            self.assertEqual(result, 1)
            self.assertTrue(worktree.is_dir())
            self.assertIn("index FAILED Fixture.Target: fixture index failure", output.getvalue())


def detail(key="a.sqlite", **fields):
    base = {
        "key": key, "done": False, "failed": False, "error": None, "inflight": False, "shards": 4, "shards_done": 0,
        "started_at": None, "lean_started_at": None, "phase": "", "jsonl_bytes": 0, "reference_bytes": None,
        "seconds": None, "declarations": None, "finished_at": None, "row": None,
    }  # fmt: skip
    return {**base, **fields}


def write_log(path: Path, *events: dict) -> None:
    path.write_text("".join(json.dumps(e) + "\n" for e in events))


def stamp(offset: float) -> str:
    from datetime import UTC, datetime

    return datetime.fromtimestamp(time.time() + offset, UTC).isoformat()


class ProgressTests(unittest.TestCase):
    def snapshot(self, root: Path, rows_built: list[bool], holder, details=None, options=None, details_by_row=None):
        worktree = root / "ws-v1"
        work = []
        for i, built in enumerate(rows_built):
            row = {"name": f"Row{i}"}
            step = {"version": "v1", "commit": "c", "worktree": worktree, "module": f"M{i}"}
            if built:
                olean = worktree / ".lake/build/lib/lean" / f"M{i}.olean"
                olean.parent.mkdir(parents=True, exist_ok=True)
                olean.touch()
            work.append((row, step))
        details_by_row = details_by_row or {}
        with (
            patch.object(provision_module, "_work", return_value=work),
            patch.object(provision_module.engine, "measure_version", return_value=("v1", "c")),
            patch.object(provision_module.engine, "RUNS_ROOT", root / "runs"),
            patch.object(provision_module.scheduler, "holder", return_value=holder),
            patch.object(provision_module, "_index_detail", side_effect=lambda row, version, since: details_by_row.get(row["name"], details)),
            patch.object(provision_module.provision_view, "process_stats", return_value={"lean": 3, "lake": 1, "cache": 0, "cpu_percent": 250, "cores": 8, "rss_gb": 4.5, "available_gb": 12.0}),
            patch.object(provision_module, "LOGS", root / "logs"),
        ):
            return provision_module.snapshot(options or ProvisionOptions())

    def test_rows_count_built_and_indexed_and_idle_shows_waiting(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = self.snapshot(Path(temporary), [True, False], None, detail(done=True))
        workspace = data["workspaces"][0]
        self.assertEqual((workspace["done"], workspace["rows"]), (1, 2))
        self.assertEqual(workspace["stage"], "waiting")
        self.assertFalse(data["running"])
        self.assertIn("not running", provision_module.render(data))

    def test_built_but_unindexed_row_shows_indexing_while_running(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "logs").mkdir()
            (root / "logs" / "ws-v1.log").write_text("=== provisioning ws-v1\n")
            holder = {"pid": 1, "prefix": "provision:progress", "started": "2026-01-01T00:00:00+00:00"}
            data = self.snapshot(root, [True, False], holder, detail(inflight=True, row="Row0", shards_done=1, started_at=time.time() - 42, lean_started_at=time.time() - 42))
        workspace = data["workspaces"][0]
        self.assertEqual(workspace["done"], 0)
        self.assertEqual(workspace["current"], "Row0")
        self.assertIn("indexing Row0 (shards 1/4", workspace["stage"])
        self.assertAlmostEqual(workspace["fraction"], 0.25)

    def test_stale_log_never_shows_live_percent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "logs").mkdir()
            (root / "logs" / "ws-v1.log").write_text("=== provisioning x\n$ lake build M0\n[1/10] Building\n")
            data = self.snapshot(root, [False], None)
        self.assertEqual(data["workspaces"][0]["stage"], "waiting")
        self.assertEqual(data["workspaces"][0]["fraction"], 0.0)

    def test_index_facts_count_finished_shards_and_ignore_an_attempt_from_before_this_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "x.sqlite"
            write_log(
                path.with_suffix(".log.jsonl"),
                {"event": "build_started", "at": stamp(-100), "row": "R", "shards": 4},
                {"event": "lean_started", "at": stamp(-99), "shards": 4},
                {"event": "lean_finished", "at": stamp(-50), "shard": 2, "returncode": 0},
            )
            (Path(temporary) / "x.shard0of4.jsonl").write_bytes(b"12345")
            (Path(temporary) / "x.shard1of4.jsonl").write_bytes(b"123")
            live = provision_view.index_facts(path, time.time() - 200)
            stale = provision_view.index_facts(path, time.time() - 10)
        self.assertEqual((live["inflight"], live["shards_done"], live["shards"], live["jsonl_bytes"], live["phase"]), (True, 1, 4, 8, "lean"))
        self.assertFalse(stale["inflight"])

    def test_shared_index_counts_once_and_workspace_is_marked_ready(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = self.snapshot(Path(temporary), [True, True, True], None, detail("shared.sqlite", done=True, seconds=120, finished_at=time.time() - 60))
        workspace = data["workspaces"][0]
        self.assertEqual((workspace["indexes_done"], workspace["indexes_needed"], workspace["index_rows_shared"]), (1, 1, 3))
        self.assertTrue(workspace["ready"])
        self.assertEqual(data["ready"], ["ws-v1"])
        self.assertEqual((data["primary"]["indexes"], data["primary"]["index_rows_shared"]), (1, 2))
        self.assertIn("1/1 ×3", provision_module.render(data))
        self.assertIn("READY", provision_module.render(data))

    def test_index_failure_reports_short_reason_and_log_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = self.snapshot(Path(temporary), [True], None, detail("bad.sqlite", failed=True, error="Lean declaration index timed out after 1800s", row="Row0"))
        self.assertEqual(data["failed_items"], 1)
        self.assertIn("timed out after 1800s", data["failures"][0]["reason"])
        self.assertTrue(data["failures"][0]["log"].endswith("bad.log.jsonl"))
        self.assertIn("timed out after 1800s", provision_module.render(data))

    def test_build_log_failure_and_modules_progress(self):
        sections = provision_view.provision_sections("=== provisioning w at 2026-01-01 00:00:00\n$ lake build M0  (in /w)\n[exit 1 after 12s]\n")
        self.assertEqual(provision_view.log_failure(sections, live=False), "lake build M0 exit 1 after 12s")
        running = provision_view.provision_sections("=== provisioning w at 2026-01-01 00:00:00\n$ lake build M0  (in /w)\n[3/9] x\n")
        self.assertIsNone(provision_view.log_failure(running, live=True))
        self.assertIn("no exit line", provision_view.log_failure(running, live=False))

    def test_eta_uses_project_median_of_finished_builds_and_counts_shared_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            index = root / "runs" / "cache" / "index"
            index.mkdir(parents=True)
            now = stamp(-5)
            write_log(
                index / "old.log.jsonl",
                {"event": "build_started", "at": now, "row": "A", "version": "v1", "commit": "c", "shards": 4},
                {"event": "build_finished", "at": now, "seconds": 100, "declarations": 5},
            )
            shared = detail("s.sqlite")
            data = self.snapshot(root, [True, True], None, shared)
        self.assertEqual(data["eta"]["indexes_left"], 1)
        self.assertEqual(data["eta"]["seconds"], 100)
        self.assertEqual(data["recent"][0]["declarations"], 5)

    def test_now_section_shows_inflight_index_processes_and_fits_width(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "logs").mkdir()
            (root / "logs" / "ws-v1.log").write_text("=== provisioning ws-v1\n")
            holder = {"pid": 1, "prefix": "provision:all", "started": "2026-01-01T00:00:00+00:00", "argv": ["arena", "provision", "--primary"]}
            data = self.snapshot(root, [True], holder, detail(inflight=True, row="Pkg.Row0", shards_done=2, phase="lean", jsonl_bytes=5_000_000, started_at=time.time() - 30, lean_started_at=time.time() - 30))
            text = provision_module.render(data)
        self.assertEqual(data["now"]["indexes"][0]["shards_done"], 2)
        self.assertEqual(data["now"]["processes"]["lean"], 3)
        self.assertIn("shards 2/4", text)
        self.assertIn("CPU 250% of 800%", text)
        self.assertTrue(all(len(line) <= 120 for line in text.splitlines()))
        json.dumps(data)

    def test_process_stats_reports_available_memory(self):
        stats = provision_view.process_stats(Path("/nonexistent-root"), sample=0)
        self.assertEqual(stats["lean"], 0)
        self.assertIn("available_gb", stats)
