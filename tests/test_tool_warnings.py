from unittest.mock import patch

from arena import tools
from tests.test_tools_compile import CascadeCase


def _warning(line, message):
    return {"severity": "warning", "proof_line": line, "message": message}


class ToolWarningTests(CascadeCase):
    def test_passing_compile_shows_proof_warnings_once_with_lines(self):
        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  trivial"]})
        node = tools._nodes("logic")[1].nodes[-1]
        diagnostics = [
            _warning(2, "'all_goals assumption' tactic does nothing\nnote: x"),
            _warning(5, "'all_goals assumption' tactic does nothing"),
            _warning(1, "declaration uses `sorry`"),
        ]
        result = {"compat": {}, "diagnostics": diagnostics}
        with patch.object(tools, "_primary", return_value=result):
            shown = "\n".join(tools._compile_item("T", "logic", node.id, result, "filed")["item"]["lines"])
        self.assertIn("line 2 warning: 'all_goals assumption' tactic does nothing (also lines 5)", shown)
        self.assertNotIn("sorry", shown)

    def test_warning_list_is_capped(self):
        diagnostics = [_warning(i, f"w{i}") for i in range(1, 12)]
        result = {"diagnostics": diagnostics}
        with patch.object(tools, "_primary", return_value=result):
            lines = tools._proof_warnings(result)
        self.assertEqual(len(lines), 9)


class OtherToolWarningTests(CascadeCase):
    def test_try_output_warnings_use_proof_lines_and_skip_sorry(self):
        output = (
            "F.lean:12:2: warning: unused variable `h`\nnote: x\n"
            "F.lean:13:2: warning: declaration uses 'sorry'\n"
            "F.lean:14:0: error: boom\n"
        )
        self.assertEqual(
            tools._output_warnings(output, 10), ["line 3 warning: unused variable `h`"]
        )
        self.assertEqual(tools._output_warnings("F.lean:3:0: error: x", 1), [])

    def test_step_goal_warnings_are_parsed_with_proof_lines(self):
        from arena import step_goals

        output = "F.lean:30:2: warning: linter says\nF.lean:31:2: warning: declaration uses 'sorry'\n"
        self.assertEqual(step_goals.proof_warnings(output, 28), [{"proof_line": 3, "message": "linter says"}])

    def test_outline_step_shows_only_that_steps_warnings(self):
        recorded = [{"proof_line": 2, "message": "inside"}, {"proof_line": 9, "message": "elsewhere"}]
        step = type("S", (), {"id": "s1", "first_line": 1, "last_line": 3, "before": "g", "after": "h", "text": "x"})()
        fake = type("N", (), {"steps": [step], "holes": [], "proof_id": "p", "id": "n1"})()
        with patch.object(tools.campaign, "step_warnings", return_value=recorded):
            lines, _ = tools._outline("T", "logic", fake, "s1")
        shown = "\n".join(lines)
        self.assertIn("line 2 warning: inside", shown)
        self.assertNotIn("elsewhere", shown)


class HeartbeatSplitTests(CascadeCase):
    TRACE = "\n".join(
        [
            "[Elab.step] [9000.000000] ✅️ arena_hb_tac 14 2 0 14",
            "  [Meta.synthInstance] [6000.000000] ✅️ Foo",
            "    [Meta.isDefEq] [1000.000000] ✅️ a =?= b",
            "  [Meta.isDefEq] [2000.000000] ✅️ c =?= d",
            "[Elab.command] [5.000000] ✅️ other",
        ]
    )

    def test_trace_splits_a_step_by_kind_with_nesting_subtracted(self):
        from arena import profile

        parts = profile.parse_trace(self.TRACE, 4)[(10, 2, 0)]
        self.assertEqual({k: round(v) for k, v in parts.items()}, {"elab": 1, "instance": 5, "unify": 3})

    def test_split_lines_show_only_with_content(self):
        from arena import reply

        costly = [{"proof_line": 11, "head": "exact", "hb": 846, "parts": {"instance": 520, "unify": 180, "elab": 146}}]
        self.assertEqual(
            reply.split_lines(costly)[1], "L11 exact 846 HB: instances 520, unify 180, elab 146"
        )
        self.assertEqual(reply.split_lines([]), [])
        self.assertEqual(reply.split_lines([{"proof_line": 1, "hb": 5, "parts": {}}]), [])
