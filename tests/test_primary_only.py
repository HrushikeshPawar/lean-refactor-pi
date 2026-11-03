"""A run leases, warms and compiles the row's measurement pin alone."""

import importlib
import unittest
from pathlib import Path
from unittest import mock

from arena import engine, lean_health, lean_session, scheduler

run_cli = importlib.import_module("arena.cli.run")

ROW = {"name": "T", "proof_length": 5, "version_info": [{"v4.26.0": "a"}, {"v4.27.0": "b"}, {"v4.25.0": "c"}]}
PIN = ("v4.27.0", "b")


class PrimaryOnlyTests(unittest.TestCase):
    def test_a_lease_names_only_the_primary_project(self):
        sent = []

        def request(payload, *_args):
            sent.append(payload)
            return {"ok": True, "pid": 1}

        with (
            mock.patch.object(engine, "workspace", side_effect=lambda _row, version, _commit: Path(f"/w/{version}")),
            mock.patch.object(lean_session, "ensure_service", return_value="/sock"),
            mock.patch.object(lean_session, "request", side_effect=request),
        ):
            self.assertIsNone(run_cli.start_lean_session(Path("/tmp"), ROW, "r"))
        lease = next(item for item in sent if item["op"] == "lease")
        self.assertEqual(lease["primary"], "/w/v4.27.0")
        self.assertNotIn("others", lease)
        self.assertEqual(scheduler.row_projects(ROW, workspace_fn=lambda _r, v, _c: Path(f"/w/{v}")), [Path("/w/v4.27.0")])

    def test_no_warm_up_is_requested_for_another_pin(self):
        warmed = []

        def warm(_row, version, _commit, _slots, lane="model"):
            warmed.append((version, lane))
            return {"ok": True, "workers": 1, "seconds": [1.0], "failed": []}

        with mock.patch.object(engine, "measure_version", return_value=PIN):
            report = lean_health.gate(
                "T",
                2,
                row_fn=lambda _name: ROW,
                warm_fn=warm,
                check_fn=lambda *_a, **_k: {"seconds": 1.0, "passed": True, "timed_out": False},
                log=lambda _m: None,
            )
        self.assertEqual(warmed, [("v4.27.0", "model")])
        self.assertEqual(list(report["versions"]), ["v4.27.0"])
        self.assertNotIn("pending", report)

    def test_a_candidate_is_verified_on_the_primary_alone(self):
        compiled = []

        def compile_version(_row, _proof, version, _commit, **_kwargs):
            compiled.append(version)
            return {"passed": True, "heartbeats": 10}

        with (
            mock.patch.object(engine, "problem", return_value=ROW),
            mock.patch.object(engine, "measure_version", return_value=PIN),
            mock.patch.object(engine, "validate_proof", return_value=1),
            mock.patch.object(engine, "compile_version", side_effect=compile_version),
            mock.patch("arena.scoring.metrics", return_value={}),
            mock.patch("arena.scoring.local_proxy", return_value=0.0),
        ):
            for mode in ("fast", "full"):
                result = engine.evaluate("T", "by trivial", mode)
                self.assertEqual(list(result["compat"]), ["v4.27.0"])
        self.assertEqual(compiled, ["v4.27.0", "v4.27.0"])


class AllToolchainsTests(unittest.TestCase):
    """`--all-toolchains` (ARENA_ALL_TOOLCHAINS=1) adds every other pin to the lease, the warm-up and the holds."""

    def test_off_there_are_no_other_pins_and_on_there_are_two(self):
        with mock.patch.object(engine, "measure_version", return_value=PIN):
            self.assertEqual(engine.other_versions(ROW), [])
            with mock.patch.dict("os.environ", {engine.ALL_TOOLCHAINS_ENV: "1"}):
                self.assertEqual(engine.other_versions(ROW), [("v4.26.0", "a"), ("v4.25.0", "c")])

    def test_on_the_lease_and_the_warm_up_include_the_provisioned_other_pins(self):
        sent, warmed = [], []

        def workspace(_row, version, _commit):
            if version == "v4.25.0":
                raise FileNotFoundError(version)  # not provisioned: left out, never counted as passing
            return Path(f"/w/{version}")

        def warm(_row, version, _commit, _slots, lane="model"):
            warmed.append((version, lane))
            return {"ok": True, "workers": 1, "seconds": [1.0], "failed": []}

        def request(payload, *_args):
            sent.append(payload)
            return {"ok": True, "pid": 1}

        with (
            mock.patch.dict("os.environ", {engine.ALL_TOOLCHAINS_ENV: "1"}),
            mock.patch.object(engine, "measure_version", return_value=PIN),
            mock.patch.object(engine, "workspace", side_effect=workspace),
            mock.patch.object(lean_session, "ensure_service", return_value="/sock"),
            mock.patch.object(lean_session, "request", side_effect=request),
        ):
            self.assertIsNone(run_cli.start_lean_session(Path("/tmp"), ROW, "r"))
            lease = next(item for item in sent if item["op"] == "lease")
            self.assertEqual((lease["primary"], lease["others"]), ("/w/v4.27.0", ["/w/v4.26.0"]))
            self.assertEqual(
                scheduler.row_projects(ROW), [Path("/w/v4.27.0"), Path("/w/v4.26.0")]
            )
            lean_health.gate(
                "T",
                2,
                row_fn=lambda _name: ROW,
                warm_fn=warm,
                check_fn=lambda *_a, **_k: {"seconds": 1.0, "passed": True, "timed_out": False},
                log=lambda _m: None,
            )
        self.assertEqual(
            warmed, [("v4.27.0", "model"), ("v4.26.0", "background"), ("v4.25.0", "background")]
        )
