"""scratch (and code mode's run) name the parents of an attempt like compile does; goal already names its node."""

from unittest.mock import patch

from arena import campaign, text, tools
from tests.test_tools_read_goal_search import ToolCase

WHOLE = "theorem t : True := by\n  trivial"


class NamedParentsOtherToolsTests(ToolCase):
    def parent(self):
        node = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})["items"][0]["node"]
        return node, tools._node("logic", node).proof_id

    def rows(self, phase):
        return [e for e in campaign.events(self.directory) if e.get("kind") == "scratch" and e.get("phase") == phase]

    def test_whole_proof_is_filed_under_the_named_parent_and_rows_carry_it(self):
        node, proof_id = self.parent()
        item = tools.scratch_tool("T", "logic", {"from": [node], "code": WHOLE})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["promotion"]["derivation"]["type"], "edited_from")
        self.assertEqual(item["promotion"]["derivation"]["from"], [proof_id])
        (accepted,), (outcome,) = self.rows("accepted"), self.rows("outcome")
        self.assertEqual(accepted["from"], [proof_id])
        self.assertEqual(outcome["from"], [proof_id])

    def test_new_files_a_root(self):
        item = tools.scratch_tool("T", "logic", {"from": ["new"], "code": WHOLE})["items"][0]
        self.assertEqual(item["promotion"]["derivation"], {**item["promotion"]["derivation"], "type": "root", "from": []})
        self.assertEqual(self.rows("accepted")[0]["from"], ["new"])

    def test_probe_rows_carry_from(self):
        node, proof_id = self.parent()
        built = {"path": "p", "text": "", "head": 0, "start_line": 1, "end_line": 1, "offset": 0}
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch("arena.scoring.reference", return_value=(1000, 10000)),
            patch.object(tools.engine, "candidate_file", return_value=built),
            patch.object(tools.engine, "run_lean", return_value=(0, "")),
        ):
            tools.scratch_tool("T", "logic", {"from": [node], "code": "#check Nat"})
        self.assertEqual(self.rows("accepted")[0]["from"], [proof_id])
        self.assertEqual(self.rows("outcome")[0]["from"], [proof_id])

    def test_missing_from_is_rejected_with_a_ledger_row(self):
        request = {"code": WHOLE}
        result = tools.scratch_tool("T", "logic", request)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "from_needed")
        self.assertEqual(self.rows("accepted"), [])
        (row,) = [e for e in campaign.events(self.directory) if e.get("kind") == "rejected"]
        self.assertEqual((row["tool"], row["code"], row["arguments"]), ("scratch", "from_needed", request))

    def test_unknown_parent_is_rejected(self):
        result = tools.scratch_tool("T", "logic", {"from": ["n99"], "code": WHOLE})
        self.assertEqual(result["error"]["code"], "unknown_parent")

    def test_anchor_fixes_the_parent_and_from_may_only_repeat_it(self):
        node, proof_id = self.parent()
        anchor = {"node": node, "steps": [1, 1]}
        other = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  exact trivial"]})["items"][0]["node"]
        bad = tools.scratch_tool("T", "logic", {"replacement": "trivial", "at": anchor, "from": [other]})
        self.assertEqual(bad["error"]["code"], "from_mismatch")
        same = tools.scratch_tool("T", "logic", {"replacement": "trivial", "at": anchor, "from": [node]})["items"][0]
        self.assertEqual(same["promotion"]["derivation"]["from"], [proof_id])
        omitted = tools.scratch_tool("T", "logic", {"replacement": "exact trivial", "at": anchor})["items"][0]
        self.assertEqual(omitted["promotion"]["derivation"]["from"], [proof_id])

    def test_goal_already_requires_its_node(self):
        result = tools.goal_tool("T", "logic", {"line": 1})
        self.assertFalse(result["ok"])

    def test_code_mode_text_shows_from_on_compile_and_scratch(self):
        ideas = text.render("packet/code-mode.ideas")
        self.assertIn('compile the result with `from: ["n7"]`', ideas)
        self.assertIn('tools.scratch({code, from: ["n7"]})', ideas)
        self.assertIn("free-standing probe", text.render("tools/scratch.params.from"))
