"""The run's best is checked on every required toolchain at each spend milestone, and Sol is told of a failure."""

from pathlib import Path
from unittest.mock import patch

from arena import campaign, team_reply
from tests.graph_support import FakeRunCase


class ToolchainCheckTests(FakeRunCase):
    def test_a_milestone_checks_the_best_on_the_other_pins_once_and_sol_hears_the_failure(self):
        proof = "theorem t := by\n  exact True.intro"
        with patch.object(campaign, "measure_version", return_value=("v1", "a")):
            campaign.record_evaluation("T", "logic", proof, "full", materialize_live=False,
                                       operation={"type": "root", "from": []})
            failed = {"passed": False, "outcome": "proof_error", "error_headlines": ["maximum recursion depth reached"]}
            with patch.object(campaign, "_spend_milestone", return_value=1), \
                    patch.object(campaign, "_toolchain_compile", return_value=failed) as compiled:
                self.assertTrue(campaign._toolchain_check("T", "logic"))
                self.assertFalse(campaign._toolchain_check("T", "logic"))
        self.assertEqual(compiled.call_count, 1)
        event = next(e for e in campaign.events(self.directory) if e.get("kind") == "toolchain_check")
        self.assertEqual((event["milestone"], event["status"], event["versions"]), (1, "fail", {"v2": "fail"}))
        bucket = {}
        kinds, lines = team_reply.notices(self.directory, bucket, None)
        self.assertIn("toolchain_fail", kinds)
        self.assertIn("toolchain v2 (maximum recursion depth reached)", lines[-1])
        self.assertEqual(team_reply.notices(self.directory, bucket, None)[1], [])
