"""Rejected calls say what was wrong, the valid form and the corrected call."""

from arena import tools
from tests.test_tools_compile import CascadeCase

ONE = "by\n  simp\n  ring\n  exact foo"


class RejectionMessageTests(CascadeCase):
    def scratch_anchor(self, at):
        result = tools.scratch_tool("T", "logic", {"replacement": "exact rfl", "at": at})
        self.assertEqual(result["error"]["code"], "bad_anchor")
        return result["error"]["input"]

    def test_anchor_range_names_the_nodes_real_step_and_line_counts(self):
        count = len(tools._node("logic", "n1").steps)
        steps = self.scratch_anchor({"node": "n1", "steps": [1, 99]})
        self.assertIn(f"{count} steps", steps)
        self.assertIn('"steps": [1,', steps)
        lines = self.scratch_anchor({"node": "n1", "lines": [5, 2]})
        self.assertIn("source lines 1 to", lines)
        self.assertIn("Saved nodes:", self.scratch_anchor({"node": "n99", "steps": [1, 2]}))

    def test_ref_in_handle_and_handle_in_ref_are_accepted(self):
        self.assertTrue(tools.read_tool("T", "logic", {"ref": "n1"})["ok"])
        clash = tools.read_tool("T", "logic", {"node": "n1", "handle": "decl:A"})["error"]
        self.assertIn("takes one target", clash["input"])
