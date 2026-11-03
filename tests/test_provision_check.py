import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena.cli import provision_check
from tests.test_environments import make_repo


class ProvisionCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.own = self.root / "workspaces"
        self.own.mkdir()
        self.commit = make_repo(self.root / "theirs" / "lean-proj", "one")
        self.row = {"source": "cslib"}
        self.step = {"version": "v4.30.0", "commit": self.commit, "module": "M", "worktree": self.own / "cslib-v4.30.0"}

    def run_report(self, link, built=lambda step: step["worktree"].exists()):
        with patch("arena.environments.WORKSPACES", self.own), patch.object(provision_check, "installed_toolchains", return_value={"v4.30.0"}):
            return provision_check.report([(self.row, self.step)], [self.root / "theirs"], built, link=link)

    def test_env_dir_copy_at_the_pinned_commit_is_found_and_linked_instead_of_built(self):
        lines, todo = self.run_report(link=True)
        self.assertEqual(todo, [])
        self.assertIn("(linked)", lines[0])
        self.assertEqual(self.step["worktree"].resolve(), (self.root / "theirs" / "lean-proj").resolve())

    def test_check_only_reports_and_a_missing_or_unbuilt_copy_is_listed_to_build(self):
        lines, todo = self.run_report(link=False, built=lambda step: False)
        self.assertIn("MISSING", lines[0])
        self.assertEqual(len(todo), 1)
        self.assertFalse(self.step["worktree"].exists())

    def test_extra_roots_come_from_option_and_environment(self):
        with patch.dict("os.environ", {provision_check.ENV_VAR: "/a:/b"}):
            self.assertEqual(provision_check.extra_roots("/c"), [Path("/c"), Path("/a"), Path("/b")])
