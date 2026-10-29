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

    def test_location_in_ref_points_to_handle(self):
        error = self.error({"ref": "handle:decl:Submodule.span_induction₂"})
        self.assertEqual(error["code"], "bad_ref")
        self.assertIn('"handle": "decl:Submodule.span_induction₂"', error["valid"][0])

    def test_unknown_ref_says_what_ref_takes(self):
        error = self.error({"ref": "zz9"})
        self.assertEqual(error["code"], "unknown_ref")
        self.assertIn("evidence ids", error["valid"][0])

    def test_handle_without_lean_and_view_without_node(self):
        error = self.error({"handle": "physlib:Physlib/A/B:320-450"})
        self.assertEqual(error["code"], "bad_handle")
        self.assertIn("physlib:Physlib/A/B.lean:320-450", error["valid"][0])
        error = self.error({"view": "source"})
        self.assertEqual(error["code"], "bad_target")
        self.assertIn("needs node", error["valid"][0])


if __name__ == "__main__":
    unittest.main()
