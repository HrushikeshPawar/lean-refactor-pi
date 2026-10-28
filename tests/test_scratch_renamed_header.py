"""Scratch promotes a header that states the target type under any theorem or lemma name."""

import unittest
from unittest.mock import patch

from arena import campaign, tools
from tests.test_tools_read_goal_search import ROW, ToolCase


class RenamedHeaderTests(ToolCase):
    def test_a_renamed_header_with_the_target_type_is_promoted_as_the_target(self):
        code = "lemma foo : True := by\n  trivial"
        item = tools.scratch_tool("T", "logic", {"code": code})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["context"]["form"], "full_target")
        self.assertEqual(item["code"], "theorem t : True := by\n  trivial")

    def test_a_renamed_header_is_found_after_the_target_preamble(self):
        row = {**ROW, "header": "import Mathlib\n\nopen Set Function\n\n"}
        code = "open Set Function\n\nlemma foo : True := by\n  trivial"
        with patch.object(campaign, "problem", return_value=row):
            item = tools.scratch_tool("T", "logic", {"code": code})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["code"], "open Set Function\n\ntheorem t : True := by\n  trivial")

    def test_a_different_type_stays_unpromoted(self):
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", return_value={"path": "p", "text": "", "head": 0, "offset": 0, "start_line": 1}),
            patch.object(tools.engine, "run_lean", return_value=(0, "")),
        ):
            item = tools.scratch_tool("T", "logic", {"code": "lemma foo : False := by\n  trivial"})["items"][0]
        self.assertEqual(item["promotion"]["reason"], "ambiguous_snippet")


if __name__ == "__main__":
    unittest.main()
