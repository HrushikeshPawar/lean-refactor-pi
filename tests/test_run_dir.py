import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign
from arena.run_dir import RUN_SCHEMA, Identity, RunSchemaError, open_run


class RunSchemaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)

    def write(self, text):
        (self.directory / "run-config.json").write_text(text)

    def test_stamped_config_opens(self):
        self.write(json.dumps({"run_schema": RUN_SCHEMA, "theorem": "demo", "limit_usd": 0.5, "extra": 1}))
        config = open_run(self.directory)
        self.assertEqual((config.theorem, config.limit_usd), ("demo", 0.5))

    def test_missing_stamp_is_refused(self):
        self.write(json.dumps({"theorem": "demo"}))
        with self.assertRaises(RunSchemaError) as caught:
            open_run(self.directory)
        self.assertIn(RUN_SCHEMA, str(caught.exception))
        self.assertIn(str(self.directory), str(caught.exception))

    def test_different_stamp_names_both(self):
        self.write(json.dumps({"run_schema": "v9"}))
        with self.assertRaises(RunSchemaError) as caught:
            open_run(self.directory)
        self.assertIn("v9", str(caught.exception))
        self.assertIn(RUN_SCHEMA, str(caught.exception))

    def test_corrupt_config_is_refused(self):
        self.write("{not json")
        with self.assertRaises(RunSchemaError) as caught:
            open_run(self.directory)
        self.assertIn("corrupt", str(caught.exception))

    def test_init_stamps_the_config_before_filing_the_baseline_and_the_first_ledger_row(self):
        row = {"name": "demo", "src": "theorem t : True := trivial"}
        seen = []
        with (
            patch.object(campaign, "run_dir", return_value=self.directory / "run"),
            patch.object(campaign, "problem", return_value=row),
            patch.object(campaign, "versions", return_value=[("v", "c")]),
            patch.object(campaign, "run_versions", return_value=[("v", "c")]),
            patch.object(campaign, "workspace", return_value=self.directory),
            patch.object(campaign, "packet", return_value="packet"),
            patch.object(campaign, "_copy_tracked"),
            patch.object(Path, "symlink_to"),
            patch.object(campaign, "_snapshot"),
            patch.object(campaign, "_record_reference_measurement"),
            patch.object(campaign, "_file_node", side_effect=lambda directory, *_, **__: seen.append(open_run(directory))),
            patch.object(campaign, "materialize"),
            patch.object(campaign, "events", return_value=[]),
        ):
            campaign.init("demo", "run", {"theorem": "demo", "limit_usd": 1.0})
        self.assertEqual(seen[0].limit_usd, 1.0)
        first = (self.directory / "run" / "ledger.jsonl").read_text().splitlines()[0]
        self.assertEqual(json.loads(first)["run_schema"], RUN_SCHEMA)


class IdentityFromEnv(unittest.TestCase):
    def test_all_set(self):
        env = {"ARENA_ACTOR_ID": "a", "ARENA_SESSION_ID": "s", "ARENA_JOB_ID": "j",
               "ARENA_ACTIVATION_ID": "x", "ARENA_GENERATION": "g"}
        self.assertEqual(Identity.from_env(env), Identity("a", "s", "j", "x", "g"))

    def test_actor_missing_raises(self):
        with self.assertRaises(ValueError):
            Identity.from_env({"ARENA_SESSION_ID": "s"})
