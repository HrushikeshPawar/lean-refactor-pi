"""Lanes: a lanes file, the row split, the dry-run table, --resume, and the required --agent-dir."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from arena.cli import app
from arena.cli import campaigns as rc
from arena.cli.run import RunOptions, run
from arena.run_dir import RUN_SCHEMA
from tests.pi_support import PI_AVAILABLE, FakeRun
from tests.slow import slow

ROWS = "Core.InitsUpdatesComm,Lambda.denote_suffix_irrel"


class TempCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.root / "a"
        self.b = self.root / "b"
        self.a.mkdir()
        self.b.mkdir()

    def lanes_file(self, text: str) -> Path:
        path = self.root / "lanes.yaml"
        path.write_text(text)
        return path

    def campaign(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = app(["campaign", "--plain", "--no-all-toolchains", "--prefix", "t14", *argv], exit_on_error=False, print_error=False)
        return code, out.getvalue(), err.getvalue()


class LanesFileTests(TempCase):
    def test_block_and_flow_forms_parse(self):
        path = self.lanes_file(f"# lanes\n- name: one\n  agent_dir: {self.a}\n- {{name: two, agent_dir: '{self.b}'}}\n")
        self.assertEqual(
            rc.read_lanes(path),
            [{"name": "one", "agent_dir": str(self.a)}, {"name": "two", "agent_dir": str(self.b)}],
        )

    def test_a_bad_file_is_refused(self):
        for text in (
            "- name: one\n",  # no agent_dir
            f"- name: one\n  agent_dir: {self.a}\n  extra: 1\n",
            f"- name: one\n  agent_dir: {self.a}\n- name: one\n  agent_dir: {self.b}\n",  # repeated name
            f"- name: one\n  agent_dir: {self.root}/missing\n",
            "",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rc.read_lanes(self.lanes_file(text))

    def test_rows_split_across_lanes_and_replicates_stay_together(self):
        lanes = [{"name": "one", "agent_dir": "/a"}, {"name": "two", "agent_dir": "/b"}]
        specs = rc.plan("p", ["A", "B", "C"], "openrouter", 2)
        placed = rc.assign_lanes(specs, lanes)
        self.assertEqual([(s["row"], s["lane"]) for s in placed[::2]], [("A", "one"), ("B", "two"), ("C", "one")])
        for row in "ABC":
            self.assertEqual(len({s["lane"] for s in placed if s["row"] == row}), 1)
        self.assertEqual(placed[2]["agent_dir"], "/b")


class DryRunTests(TempCase):
    def test_lane_table_and_each_lanes_runs(self):
        path = self.lanes_file(f"- name: one\n  agent_dir: {self.a}\n- name: two\n  agent_dir: {self.b}\n")
        code, out, _ = self.campaign("--lanes", str(path), "--rows", ROWS, "--profile", "openrouter",
                                     "--replicates", "1", "--dry-run", "--show-commands")
        self.assertEqual(code, 0)
        self.assertIn(f"  one -> {self.a}", out)
        self.assertIn(f"  two -> {self.b}", out)
        first, second = out.split("lane one:\n")[1].split("lane two:\n")
        self.assertIn(f"--theorem {ROWS.split(',')[0]} ", first)
        self.assertIn(f"--agent-dir {self.a}", first)
        self.assertIn(f"--theorem {ROWS.split(',')[1]} ", second)
        self.assertIn(f"--agent-dir {self.b}", second)

    def test_agent_dir_or_lanes_is_required_and_exclusive(self):
        base = ("--rows", ROWS, "--profile", "openrouter", "--dry-run")
        both = self.campaign("--agent-dir", str(self.a), "--lanes", str(self.lanes_file("")), *base)
        self.assertEqual(both[0], 2)
        missing = self.campaign("--agent-dir", str(self.root / "missing"), *base)
        self.assertEqual(missing[0], 2)
        self.assertIn("not a directory", missing[2])


class ResumeTests(TempCase):
    def make_run(self, name: str, stamped: bool) -> None:
        directory = self.root / "runs" / name
        directory.mkdir(parents=True)
        config = {"theorem": "Core.InitsUpdatesComm", "profile": "openrouter", "limit_usd": 0.5, "thinking": "high"}
        (directory / "run-config.json").write_text(json.dumps({**config, **({"run_schema": RUN_SCHEMA} if stamped else {})}))

    def test_resume_refuses_an_unstamped_run_and_accepts_a_stamped_one(self):
        self.make_run("old", stamped=False)
        self.make_run("new", stamped=True)
        with patch.object(rc, "RUNS", self.root / "runs"):
            code, _, err = self.campaign("--agent-dir", str(self.a), "--resume", "old", "--dry-run")
            self.assertEqual(code, 2)
            self.assertIn("run_schema", err)
            code, out, _ = self.campaign("--agent-dir", str(self.a), "--resume", "new", "--dry-run", "--show-commands")
        self.assertEqual(code, 0)
        line = next(line for line in out.splitlines() if "--run-id new" in line)
        self.assertIn("arena run --resume-run", line)
        self.assertIn("--limit-usd 0.5", line)
        self.assertNotIn("seed", line)

    def test_resume_launches_the_runs_on_the_given_lanes(self):
        self.make_run("new", stamped=True)
        self.make_run("newer", stamped=True)
        path = self.lanes_file(f"- name: one\n  agent_dir: {self.a}\n- name: two\n  agent_dir: {self.b}\n")
        launched = MagicMock(return_value=0)
        with (
            patch.object(rc, "RUNS", self.root / "runs"),
            patch.object(rc, "_run_campaign", launched),
            patch.object(rc.scheduler, "CampaignLock", MagicMock()),
        ):
            code, _, _ = self.campaign("--lanes", str(path), "--resume", "new", "newer")
        self.assertEqual(code, 0)
        specs = launched.call_args.args[3]
        self.assertEqual([(s["run_id"], s["lane"], s["resume"]) for s in specs],
                         [("new", "one", True), ("newer", "two", True)])


class RunAgentDirTests(TempCase):
    def test_run_requires_agent_dir(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            app(["run", "--profile", "openrouter", "--theorem", "Core.InitsUpdatesComm", "--run-id", "r"])
        self.assertEqual(caught.exception.code, 2)

    def test_run_refuses_a_missing_agent_dir(self):
        err = io.StringIO()
        options = RunOptions(profile="openrouter", theorem="Core.InitsUpdatesComm", run_id="lanes-none",
                             agent_dir=self.root / "missing", dry_run=True, plain=True)
        with contextlib.redirect_stderr(err):
            self.assertEqual(run(options), 2)
        self.assertIn("--agent-dir", err.getvalue())


@slow
@unittest.skipUnless(PI_AVAILABLE, "pi and the Strata fixture are required")
class UsageLimitTests(unittest.TestCase):
    def test_a_usage_limit_error_ends_the_run_as_usage_limit(self):
        read = {"tool_calls": [{"name": "read", "arguments": {"node": "n1"}}]}
        run = FakeRun([read, read, read], env={"ARENA_FAKE_USAGE_LIMIT_AT": "2"}, session=False)
        self.addCleanup(run.cleanup)
        run.run(guard=False)
        self.assertEqual(run.json("result.json")["stop_reason"], "usage_limit")


if __name__ == "__main__":
    unittest.main()
