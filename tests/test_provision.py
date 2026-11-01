import importlib
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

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


class ProgressTests(unittest.TestCase):
    def snapshot(self, root: Path, rows_built: list[bool], holder, index_state=(False, None, False)):
        worktree = root / "ws-v1"
        work = []
        for i, built in enumerate(rows_built):
            row = {"name": f"Row{i}"}
            step = {"version": "v1", "worktree": worktree, "module": f"M{i}"}
            if built:
                olean = worktree / ".lake/build/lib/lean" / f"M{i}.olean"
                olean.parent.mkdir(parents=True, exist_ok=True)
                olean.touch()
            work.append((row, step))
        with (
            patch.object(provision_module, "_work", return_value=work),
            patch.object(provision_module.engine, "measure_version", return_value=("v1", "c")),
            patch.object(provision_module.scheduler, "holder", return_value=holder),
            patch.object(provision_module, "_index_state", return_value=index_state),
            patch.object(provision_module, "LOGS", root / "logs"),
        ):
            return provision_module.snapshot(ProvisionOptions())

    def test_rows_count_built_and_indexed_and_idle_shows_waiting(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = self.snapshot(Path(temporary), [True, False], None, (True, None, False))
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
            data = self.snapshot(root, [True, False], holder, (False, 42.0, False))
        workspace = data["workspaces"][0]
        self.assertEqual(workspace["done"], 0)
        self.assertEqual(workspace["current"], "Row0")
        self.assertEqual(workspace["stage"], "indexing (lean, 42s)")
        self.assertAlmostEqual(workspace["fraction"], 0.25)

    def test_stale_log_never_shows_live_percent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "logs").mkdir()
            (root / "logs" / "ws-v1.log").write_text("=== provisioning x\n$ lake build M0\n[1/10] Building\n")
            data = self.snapshot(root, [False], None)
        self.assertEqual(data["workspaces"][0]["stage"], "waiting")
        self.assertEqual(data["workspaces"][0]["fraction"], 0.0)
