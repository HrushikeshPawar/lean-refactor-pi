"""A usage-limit refusal is known $0 spend, so the same run resumes on another agent dir."""

import tempfile
import unittest
from pathlib import Path

from tests.pi_support import PI_AVAILABLE, FakeRun, usd_output_tokens
from tests.slow import slow

READ = {"tool_calls": [{"name": "read", "arguments": {"node": "n1"}}]}
# Under the usage-limit stop, and high enough that the resumed call is what crosses it.
LIMIT = "0.01"


@slow
@unittest.skipUnless(PI_AVAILABLE, "pi and the Strata fixture are required")
class UsageLimitResumeTests(unittest.TestCase):
    def test_a_refused_request_is_known_zero_and_resumes_on_another_agent_dir(self):
        first = FakeRun([READ, READ, READ], env={"ARENA_FAKE_USAGE_LIMIT_AT": "2"}, limit=LIMIT, session=False)
        # The extension resolves the run dir from ARENA_RUN_DIR. Tests move the root, so name it.
        first.env["ARENA_RUN_DIR"] = str(first.directory)
        self.addCleanup(first.cleanup)
        first.run(guard=False)
        self.assertEqual(first.json("result.json")["stop_reason"], "usage_limit")
        stopped = first.json("cost.json")
        self.assertEqual(stopped["accounting"], "known")
        spent = float(stopped["spent_usd"])
        self.assertLessEqual(spent, 2.5)

        other = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(other, ignore_errors=True))
        crossing = {"text": "done", "usage": {"output": usd_output_tokens(0.02)}}
        second = FakeRun([crossing], "--resume-run", run_id=first.run_id, agent_dir=other, limit=LIMIT, session=False)
        second.env["ARENA_RUN_DIR"] = str(second.directory)
        self.addCleanup(second.cleanup)
        second.run(guard=False)
        self.assertEqual(second.result.returncode, 0, second.result.stderr)
        self.assertEqual(second.directory, first.directory)
        continued = second.json("cost.json")
        self.assertEqual(continued["accounting"], "known")
        resumed_spent = float(second.json("result.json")["spent_usd"])
        self.assertGreaterEqual(resumed_spent, spent)
        self.assertLessEqual(resumed_spent, 2.5)
        self.assertGreaterEqual(len(second.requests), 1)
