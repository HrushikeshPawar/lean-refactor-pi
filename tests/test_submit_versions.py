"""Per-version cold results at submit time. Lean is mocked: no test compiles anything."""

import unittest
from unittest.mock import patch

from arena.submit.gates import cold_check, cold_gate, version_status

ROW = {"name": "A.one", "source": "s", "version_info": [{"v1": "a" * 40}, {"v2": "b" * 40}]}


def _check(results, missing=()):
    """`results` maps each version to whether its mocked compile passes. Evaluate covers the primary only."""

    def workspace(row, version, commit):
        if version in missing:
            raise FileNotFoundError(version)
        return "/tmp"

    def compile_version(row, proof, version, commit, **kw):
        return {"passed": results[version], "heartbeats": 1}

    def evaluate(name, proof, mode, known=None, **kw):
        compat = {"v1": (known or {}).get("v1") or compile_version(ROW, proof, "v1", "")}
        return {"compat": compat, "tokens": 5, "heartbeat": 1, "local_proxy": 50.0}

    with (
        patch("arena.engine.problem", return_value=ROW),
        patch("arena.engine.measure_version", return_value=("v1", "a" * 40)),
        patch("arena.engine.workspace", side_effect=workspace),
        patch("arena.engine.evaluate", side_effect=evaluate),
        patch("arena.engine.compile_version", side_effect=compile_version),
        patch("arena.scoring.local_proxy", return_value=50.0),
        patch("arena.scoring.metrics", return_value={"axes": {}}),
    ):
        return cold_check("A.one", "p", memory_reader=lambda: None)


class SubmitVersionTests(unittest.TestCase):
    def test_unprovisioned_version_is_unchecked(self):
        cold = _check({"v1": True, "v2": True}, missing={"v2"})
        self.assertEqual(cold["versions"], {"v1": "pass", "v2": "unchecked"})
        self.assertEqual(version_status(ROW, cold), {"v1": "pass", "v2": "unchecked"})
        cold["recorded_proxy"] = 50.0
        self.assertTrue(any("unchecked on v2" in r for r in cold_gate(ROW, cold)))

    def test_failing_version_is_fail(self):
        cold = _check({"v1": True, "v2": False})
        self.assertEqual(cold["versions"], {"v1": "pass", "v2": "fail"})
        cold["recorded_proxy"] = 50.0
        self.assertTrue(any("failed on v2" in r for r in cold_gate(ROW, cold)))

    def test_all_pass(self):
        cold = _check({"v1": True, "v2": True})
        self.assertEqual(cold["versions"], {"v1": "pass", "v2": "pass"})
        cold["recorded_proxy"] = 50.0
        self.assertEqual(cold_gate(ROW, cold), [])
