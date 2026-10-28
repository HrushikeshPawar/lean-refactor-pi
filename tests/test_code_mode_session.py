"""--code-mode sol end to end: one `run` snippet compiles two drafts in parallel and reads a goal, on the Lean session path."""

import json
import re
import unittest

from tests.pi_support import PI_AVAILABLE, FakeRun, usd_output_tokens
from tests.slow import slow
from tests.test_runner import FIXTURE, cheap_tool, offered_tools

# Output tokens that cross the $0.1 test cap on the profile orchestrator, so the run ends after the snippet.
OVER_LIMIT = usd_output_tokens(0.12)


def snippet() -> str:
    fixture = FIXTURE.read_text()
    variant = fixture.replace("intros Hup Hinit", "intro Hup Hinit")
    assert variant != fixture
    return f"""
const drafts = {json.dumps([fixture, variant])};
const results = await Promise.all(drafts.map(text => tools.compile({{ drafts: [text], check: "lean" }})));
const goal = await tools.goal({{ node: "n2", line: 13 }});
const src = (await tools.read({{ node: "n2", view: "source" }})).details.items[0].source;
const edited = await tools.compile({{ drafts: [src.replace(/intros? Hup Hinit/, "intro Hup\\n  intro Hinit")], check: "lean" }});
print(results.map(r => r.ok), goal.ok, edited.details.items[0].node);
return results.length;
"""


@slow
@unittest.skipUnless(PI_AVAILABLE and FIXTURE.exists(), "pi and the Strata fixture are required")
class CodeModeSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        steps = [
            cheap_tool("read", {"view": "map"}),
            cheap_tool("run", {"code": snippet()}),
            cheap_tool("read", {"view": "map"}, output=OVER_LIMIT),
        ]
        cls.run_ = FakeRun(steps, "--code-mode", "sol", session=True, timeout=1200)
        try:
            cls.run_.run(guard=False)
            cls.requests = cls.run_.requests
            cls.journal = cls.run_.jsonl("trace-journal.jsonl")
            cls.problems = cls.run_.health_problems()
            cls.config = cls.run_.json("run-config.json")
        finally:
            cls.run_.cleanup()

    def inner(self) -> list[dict]:
        return [row for row in self.journal if row.get("kind") == "code_mode_call"]

    def test_run_is_offered_and_recorded_in_the_config(self):
        self.assertIn("run", offered_tools(self.requests[0]), self.run_.stdout[-2000:])
        self.assertEqual(self.config.get("code_mode"), "sol")

    def test_each_inner_call_has_its_own_operation_id_under_the_outer_call(self):
        rows = self.inner()
        self.assertEqual(sorted(row["tool"] for row in rows), ["compile", "compile", "compile", "goal", "read"],
                         self.run_.stdout[-2000:])
        ids = [row["id"] for row in rows]
        self.assertEqual(len(set(ids)), 5)
        for row in rows:
            self.assertRegex(row["id"], "^" + re.escape(row["parent"]) + r"-c[1-5]$")

    def test_a_draft_compiled_after_a_read_is_filed_under_the_node_read(self):
        compiles = [row for row in self.inner() if row["tool"] == "compile"]
        self.assertEqual([row["arguments"].get("base") for row in compiles], [None, None, "n2"])
        self.assertIn("from n2", compiles[-1]["text"])

    def test_both_compiles_filed_their_own_node_and_the_goal_read_worked(self):
        compiles = [row for row in self.inner() if row["tool"] == "compile"][:2]
        self.assertTrue(all(row["ok"] for row in self.inner()), [row["text"][:500] for row in self.inner()])
        nodes = {node for row in compiles for node in re.findall(r"\bn[23]\b", row["text"])}
        self.assertEqual(nodes, {"n2", "n3"}, [row["text"][:500] for row in compiles])

    def test_the_snippet_reply_shows_print_return_and_call_count(self):
        result = next(row for row in self.journal if row.get("kind") == "tool_result" and row.get("name") == "run")
        shown = result.get("delivered_text") or ""
        self.assertIn("[true,true] true n4", shown)
        self.assertIn("\n2\n", f"\n{shown}\n")
        self.assertNotIn("internal_error", shown)

    def test_no_internal_errors_or_tool_errors_log(self):
        self.assertEqual(self.problems, [])


if __name__ == "__main__":
    unittest.main()


OPEN_SNIPPET = """
const { execSync } = require("child_process");
const fs = require("fs");
fs.writeFileSync("scratch-note.txt", "kept");
const repo = "/mnt/SharedDrive/ActiveProjects/lean-refactor-pi";
console.log("shell", execSync(`echo ok; test -d ${repo}/runs && echo host-visible; test -s ${repo}/.env && echo env-shown || echo env-masked`,
  { encoding: "utf8" }).trim(), Object.keys(process.env).filter(name => /KEY|TOKEN/i.test(name)).length);
const src = (await tools.read({ node: "n1", view: "source" })).details.items[0].source;
const made = await tools.compile({ drafts: [src], check: "lean" });
return made.details.items[0].node;
"""


@slow
@unittest.skipUnless(PI_AVAILABLE and FIXTURE.exists(), "pi and the Strata fixture are required")
class OpenCodeModeSessionTests(unittest.TestCase):
    """--code-open: the program runs as plain Node on the host (credentials hidden), with the shell and the tool bridge."""

    @classmethod
    def setUpClass(cls):
        steps = [
            cheap_tool("run", {"code": OPEN_SNIPPET}),
            cheap_tool("run", {"code": 'return require("fs").readFileSync("scratch-note.txt", "utf8");'}),
            cheap_tool("read", {"view": "map"}, output=OVER_LIMIT),
        ]
        cls.run_ = FakeRun(steps, "--code-mode", "all", "--code-open", session=True, timeout=1200)
        try:
            cls.run_.run(guard=False)
            cls.journal = cls.run_.jsonl("trace-journal.jsonl")
            cls.problems = cls.run_.health_problems()
            cls.config = cls.run_.json("run-config.json")
        finally:
            cls.run_.cleanup()

    def shown(self) -> list[str]:
        return [row.get("delivered_text") or "" for row in self.journal
                if row.get("kind") == "tool_result" and row.get("name") == "run"]

    def test_the_program_sees_the_host_without_credentials_and_its_files_persist(self):
        first, second = self.shown()
        self.assertIn("shell ok\nhost-visible\nenv-masked 0", first, first)
        self.assertRegex(first, r'"n\d+"\n')
        self.assertIn('"kept"', second)
        self.assertTrue(self.config.get("code_open"))

    def test_no_internal_errors_or_tool_errors_log(self):
        self.assertEqual(self.problems, [])
