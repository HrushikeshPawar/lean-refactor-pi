"""A warm Lean service that cannot be had stops the start: no Pi, no spend, no cold compiles."""

import contextlib
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from arena import lean_health, lean_session, scheduler

campaigns = importlib.import_module("arena.cli.campaigns")
run_cli = importlib.import_module("arena.cli.run")

THEOREM = "Core.InitsUpdatesComm"


class FailedLeaseTests(unittest.TestCase):
    def test_a_failed_lease_stops_the_run_before_pi_with_no_spend(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "run"
            options = run_cli.RunOptions(profile="openrouter", theorem=THEOREM, run_id="lease-fail-test",
                                         limit_usd=1.0, plain=True)
            err = io.StringIO()
            real_popen = run_cli.subprocess.Popen
            pi_launches = []

            def launch(command, *args, **kwargs):
                if command[0] == "pi":
                    pi_launches.append(command)
                return real_popen(command, *args, **kwargs)

            with (
                mock.patch.object(run_cli, "run_dir", return_value=directory),
                mock.patch.object(run_cli, "packet", return_value="packet"),
                mock.patch.object(run_cli, "code_version", return_value={}),
                mock.patch.object(run_cli, "init", side_effect=lambda *a, **k: directory.mkdir()) as init,
                mock.patch.object(run_cli, "cost_report_from_ledger", return_value={"spent_usd": 0}),
                mock.patch.object(run_cli, "write_summary", return_value={}),
                mock.patch.object(run_cli, "render_text", return_value=""),
                mock.patch.object(run_cli, "langfuse_extension", return_value=None),
                mock.patch.object(run_cli, "plugin_problems", return_value=[]),
                mock.patch.object(run_cli.model_config, "catalog_price_problems", return_value=[]),
                mock.patch.object(run_cli, "start_lean_session", return_value="Lean session unavailable (down)"),
                mock.patch.object(run_cli, "lean_gate", side_effect=AssertionError("gate must not run")),
                mock.patch.object(run_cli.subprocess, "Popen", side_effect=launch),
                contextlib.redirect_stderr(err),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                code = run_cli.run(options)
            self.assertEqual(code, lean_health.EXIT_CODE)
            self.assertEqual(code, 75)
            self.assertEqual(pi_launches, [])
            self.assertIn("Lean session unavailable (down)", err.getvalue())
            init.assert_called_once()
            self.assertEqual(json.loads((directory / "cost.json").read_text()), {"spent_usd": 0})

    def test_start_lean_session_reports_a_refused_lease(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(run_cli._LEAN, {"directory": None}):
            with (
                mock.patch.object(lean_session, "ensure_service", return_value="x.sock"),
                mock.patch("arena.engine.lease_projects", return_value=("p", [])),
                mock.patch.object(lean_session, "request", return_value={"ok": False, "reason": "no room"}),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                reason = run_cli.start_lean_session(Path(tmp), {}, "r")
            self.assertIn("no room", reason)


class FailedHoldTests(unittest.TestCase):
    def test_a_failed_hold_raises_at_campaign_start(self):
        keeper = scheduler.HoldKeeper("o", 1, lambda payload, timeout: None, log=lambda _m: None)
        with self.assertRaises(scheduler.HoldError):
            keeper.start([("A", [Path("/a")])])

    def test_a_campaign_whose_hold_fails_aborts_with_the_error(self):
        source = Path(campaigns.__file__).read_text()
        self.assertNotIn("cold fallback", source)
        self.assertIn("campaign not started", source)
