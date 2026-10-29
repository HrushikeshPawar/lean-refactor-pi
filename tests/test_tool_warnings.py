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
