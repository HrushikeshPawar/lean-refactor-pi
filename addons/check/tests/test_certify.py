import unittest
from pathlib import Path
from unittest.mock import patch

from arena_check import certify as arena_certify

from arena.engine import ROOT
from tests.slow import slow


class CertificationTests(unittest.TestCase):
    def good(self, tokens=224, heartbeats=4021, passed=True):
        return {
            "tokens": tokens,
            "heartbeat": heartbeats,
            "measured_on": "v4.29.1",
            "local_proxy": 33.33,
            "compat": {"v4.29.1": {"passed": True}, "v4.27.0": {"passed": passed}},
        }

    def run_certify(self, result, provisioned=True):
        found = [("v", "c", Path("/ws") if provisioned else None)]
        with (
            patch.object(arena_certify.environments, "provisioned", return_value=found),
            patch.object(arena_certify, "evaluate", return_value=result),
            patch.object(arena_certify, "render_packet", return_value="packet"),
        ):
            return arena_certify.certify("Core.InitsUpdatesComm")

    def test_matching_reference_is_certified(self):
        self.assertEqual(self.run_certify(self.good())["status"], "certified")

    def test_calibration_and_compatibility_problems_are_reported_as_reasons(self):
        bad = self.run_certify(self.good(tokens=230, heartbeats=5000, passed=False))
        self.assertEqual(bad["status"], "failed")
        joined = " ".join(bad["reasons"])
        self.assertIn("does not compile on v4.27.0", joined)
        self.assertIn("tokens 230 differ from the published 224", joined)
        self.assertIn("drift", joined)

    def test_unprovisioned_rows_are_reported_not_failed(self):
        result = self.run_certify(self.good(), provisioned=False)
        self.assertEqual(result["status"], "unprovisioned")
        self.assertIn("unprovisioned", arena_certify.render([result]))

    @slow
    @unittest.skipUnless((ROOT / "workspaces/strata-v4.29.1").is_dir(), "Strata fixture environment is not provisioned")
    def test_the_fixture_reference_is_certified_with_real_lean(self):
        result = arena_certify.certify("Core.InitsUpdatesComm")
        self.assertEqual(result["status"], "certified", result)
        self.assertEqual(result["tokens"], {"local": 224, "published": 224})
        self.assertLess(result["heartbeats"]["drift_pct"], 5)
