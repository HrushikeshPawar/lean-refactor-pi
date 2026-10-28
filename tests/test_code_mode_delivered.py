"""A code-mode compile's delivered lines follow the snippet in the `run` reply, once."""

import json
import unittest

from tests.pi_support import PI_AVAILABLE, FakeRun, usd_output_tokens
from tests.slow import slow
from tests.test_runner import FIXTURE, cheap_tool

OVER_LIMIT = usd_output_tokens(0.12)


def snippet() -> str:
    fixture = json.dumps(FIXTURE.read_text())
    return f"""
const result = await tools.compile({{ drafts: [{fixture}], check: "lean" }});
print("CTX" + JSON.stringify(result.details.context ?? null));
return result.ok;
"""


@slow
@unittest.skipUnless(PI_AVAILABLE and FIXTURE.exists(), "pi and the Strata fixture are required")
class CodeModeDeliveredTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        steps = [
            cheap_tool("run", {"code": snippet()}),
            cheap_tool("read", {"view": "map"}, output=OVER_LIMIT),
        ]
        cls.run_ = FakeRun(steps, "--code-mode", "sol", timeout=1200)
        # The extension resolves the run dir from ARENA_RUN_DIR. Tests move the root, so name it.
        cls.run_.env["ARENA_RUN_DIR"] = str(cls.run_.directory)
        try:
            cls.run_.run(guard=False)
            cls.journal = cls.run_.jsonl("trace-journal.jsonl")
            cls.problems = cls.run_.health_problems()
        finally:
            cls.run_.cleanup()

    def test_the_run_reply_shows_the_idea_line_after_the_snippet(self):
        result = next(row for row in self.journal if row.get("kind") == "tool_result" and row.get("name") == "run")
        shown = result.get("delivered_text") or ""
        self.assertIn("CTXnull", shown, shown[-2500:])
        self.assertIn("Untried in ", shown, shown[-2500:])
        self.assertLess(shown.index("tool calls:"), shown.index("Untried in "), shown[-2500:])
        inner = [row for row in self.journal if row.get("kind") == "code_mode_call"]
        self.assertTrue(inner, self.run_.stdout[-2000:])
        self.assertTrue(all("Untried in " not in (row.get("text") or "") for row in inner),
                        [row.get("text", "")[:400] for row in inner])
        self.assertEqual(self.problems, [], self.run_.stdout[-2000:])


if __name__ == "__main__":
    unittest.main()
