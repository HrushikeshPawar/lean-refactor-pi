import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign, tools


class ReadRejectionHintTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        patcher = patch.object(campaign, "RUNS_ROOT", Path(self.temporary.name) / "runs")
        patcher.start()
        self.addCleanup(patcher.stop)
        campaign.run_dir("m").mkdir(parents=True)

    def error(self, request: dict) -> dict:
        result = tools.read_tool("T", "m", request)
        self.assertFalse(result["ok"])
        return result["error"]

    def test_location_in_ref_is_read_as_a_handle(self):
        error = self.error({"ref": "handle:decl:Submodule.span_induction₂"})
        self.assertEqual(error["code"], "unknown_handle")  # reached the handle path, not rejected for the field name

    def test_evidence_id_in_handle_is_read_as_a_ref(self):
        self.assertEqual(self.error({"handle": "d1"})["code"], "unknown_ref")

    def test_unknown_ref_says_what_ref_takes(self):
        error = self.error({"ref": "zz9"})
        self.assertEqual(error["code"], "unknown_ref")
        self.assertIn("ref takes ids", error["input"])

    def test_handle_without_lean_and_view_without_node(self):
        error = self.error({"handle": "physlib:Physlib/A/B:320-450"})
        self.assertEqual(error["code"], "bad_handle")
        self.assertIn("physlib:Physlib/A/B.lean:320-450", error["input"])
        error = self.error({"view": "source"})
        self.assertEqual(error["code"], "bad_target")
        self.assertIn("needs node", error["input"])


if __name__ == "__main__":
    unittest.main()
