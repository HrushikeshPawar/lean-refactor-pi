"""`arena submit` takes one run per row, and `--archive` needs a clean, non-workspace `--commit`."""

import subprocess
import tarfile
import unittest

from arena.submit import SubmitError
from tests.test_submit import SubmitTests as Base


class OneRunTests(unittest.TestCase):
    def setUp(self):
        # Borrow the fixture builder (runs, manifest, fake cold check) without inheriting its tests.
        self.fx = Base("test_gate_failures_block_the_file")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.root = self.fx.root

    def add_run(self, *args, **kwargs):
        return self.fx.add_run(*args, **kwargs)

    def build(self, *args, **kwargs):
        kwargs.setdefault("single_run", True)
        return self.fx.build(*args, **kwargs)

    def git(self, repo, *args):
        return subprocess.run(
            ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def repo(self):
        repo = self.root / "repo"
        repo.mkdir()
        (repo / "README.md").write_text("hi\n")
        (repo / "arena").mkdir()
        (repo / "arena" / "a.py").write_text("x = 1\n")
        for ignored in ("vendor", ".scratch", "runs"):
            (repo / ignored).mkdir()
            (repo / ignored / "f").write_text("x")
        (repo / ".gitattributes").write_text("vendor export-ignore\n.scratch export-ignore\nruns export-ignore\n")
        self.git(repo, "init", "-q")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-qm", "init")
        return repo

    def test_one_run_two_runs_on_one_row_are_refused_naming_the_row(self):
        self.add_run("left", proxy=80.0)
        self.add_run("right", proxy=70.0)
        with self.assertRaisesRegex(SubmitError, "A.one"):
            self.build("left", "right")
        self.assertEqual(self.build("left").code, 0)

    def test_one_run_dirty_head_is_refused_but_a_clean_commit_is_not(self):
        self.add_run("good")
        repo = self.repo()
        (repo / "README.md").write_text("changed\n")
        with self.assertRaisesRegex(SubmitError, "dirty"):
            self.build("good", archive=True, commit="HEAD", repo=repo)
        self.git(repo, "checkout", "--", "README.md")
        self.assertEqual(self.build("good", archive=True, commit="HEAD", repo=repo).code, 0)

    def test_one_run_archive_needs_a_commit(self):
        self.add_run("good")
        with self.assertRaisesRegex(SubmitError, "--commit"):
            self.build("good", archive=True, repo=self.repo())

    def test_one_run_workspace_commit_is_refused(self):
        self.add_run("good")
        repo = self.repo()
        self.git(repo, "commit", "-q", "--allow-empty", "-m", "GitButler Workspace Commit")
        with self.assertRaisesRegex(SubmitError, "workspace"):
            self.build("good", archive=True, commit="HEAD", repo=repo)
        base = self.git(repo, "rev-parse", "HEAD~1").strip()
        self.git(repo, "checkout", "-q", "-b", "side", base)
        (repo / "b").write_text("b")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-qm", "side")
        self.git(repo, "checkout", "-q", "-")
        self.git(repo, "merge", "-q", "--no-ff", "-m", "gitbutler workspace merge", "side")
        with self.assertRaisesRegex(SubmitError, "workspace"):
            self.build("good", archive=True, commit="HEAD", repo=repo)
        self.git(repo, "commit", "-q", "--amend", "-m", "Merge pull request #3")
        self.assertEqual(self.build("good", archive=True, commit="HEAD", repo=repo, overwrite=True).code, 0)

    def test_one_run_archive_lists_readme_at_top_and_no_vendor_scratch_runs(self):
        self.add_run("good")
        result = self.build("good", archive=True, commit="HEAD", repo=self.repo())
        with tarfile.open(result.directory / "code.tar.gz") as bundle:
            names = bundle.getnames()
        self.assertIn("README.md", names)
        self.assertFalse([n for n in names if n.split("/")[0] in {"vendor", ".scratch", "runs"}])


if __name__ == "__main__":
    unittest.main()
