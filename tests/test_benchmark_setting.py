import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import engine

provision = importlib.import_module("arena.cli.provision")  # `arena.cli.provision` the attribute is the command

ROW = {
    "name": "r",
    "source": "src",
    "file_path": "A/B.lean",
    "version_info": [{"v4.1.0": "a" * 40}, {"v4.2.0": "b" * 40}],
}


class BenchmarkSettingTest(unittest.TestCase):
    def test_missing_key_names_the_setting(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text("[tool.arena]\n")
            with patch.object(engine, "ROOT", Path(tmp)), self.assertRaises(RuntimeError) as caught:
                engine.benchmark_path()
        self.assertIn("[tool.arena] benchmark", str(caught.exception))

    def test_path_is_relative_to_root(self):
        self.assertTrue(engine.benchmark_path().is_file())

    def _provisioned(self, **flags):
        seen = []
        with (
            patch.object(provision, "row_for", return_value=ROW),
            patch.object(engine, "measure_version", return_value=("v4.2.0", "b" * 40)),
            patch.object(provision, "provision", side_effect=lambda step, *a, **k: seen.append(step["version"])),
            patch.object(provision, "LOGS", Path(tempfile.mkdtemp())),
        ):
            provision._execute(provision.ProvisionOptions(row="r", **flags))
        return seen

    def test_primary_resolves_only_the_measurement_version(self):
        self.assertEqual(self._provisioned(primary=True), ["v4.2.0"])

    def test_rest_resolves_the_other_versions(self):
        self.assertEqual(self._provisioned(rest=True), ["v4.1.0"])

    def test_no_row_provisions_every_row_once_per_workspace_and_module(self):
        rows = [{"name": "a", "source": "s"}, {"name": "b", "source": "s"}]
        steps = {"a": [{"version": "v1", "worktree": Path("w1"), "module": "M", "commit": "c" * 40}],
                 "b": [{"version": "v1", "worktree": Path("w1"), "module": "M", "commit": "c" * 40},
                       {"version": "v1", "worktree": Path("w1"), "module": "N", "commit": "c" * 40}]}
        benchmark = Path(tempfile.mkdtemp()) / "bench.jsonl"
        benchmark.write_text("".join(json.dumps(row) + "\n" for row in rows))
        built = []
        with (
            patch.object(engine, "benchmark_path", return_value=benchmark),
            patch.object(provision, "plan", side_effect=lambda row: steps[row["name"]]),
            patch.object(provision, "ROOT", Path(".")),
            patch.object(engine, "measure_version", return_value=("v0", "d" * 40)),
            patch.object(provision, "provision", side_effect=lambda step, *a, **k: built.append(step["module"])),
            patch.object(provision, "LOGS", Path(tempfile.mkdtemp())),
            patch("sys.stdout"),
        ):
            self.assertEqual(provision.execute(provision.ProvisionOptions()), 0)
        self.assertEqual(built, ["M", "N"])


if __name__ == "__main__":
    unittest.main()
