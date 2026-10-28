import json
import tempfile
import unittest
from pathlib import Path

from arena_legacy_runs.adapters_v7_v8 import adapted, era_of, normalize_row, require_schema


class AdapterTests(unittest.TestCase):
    def test_old_rows_and_config_read_in_the_v10_shape(self):
        self.assertEqual(normalize_row({"type": "candidate", "candidate_id": "p1"}), {"type": "candidate", "candidate_id": "p1", "proof_id": "p1", "kind": "candidate"})
        row = normalize_row({"kind": "verification", "job_id": "j", "evaluation_id": "e"})
        self.assertEqual(row["check_id"], "legacy:j:e")

    def test_an_unstamped_run_is_overlaid_and_never_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "old"
            run.mkdir()
            (run / "run-config.json").write_text(json.dumps({"theorem": "T", "soft_cap_usd": 0.5}))
            (run / "ledger.jsonl").write_text(json.dumps({"type": "candidate", "candidate_id": "p1"}) + "\n")
            self.assertIsNone(require_schema(run))
            self.assertEqual(era_of(run), "v7")
            with adapted(run) as overlay:
                self.assertEqual(overlay.name, "old")
                config = json.loads((overlay / "run-config.json").read_text())
                self.assertEqual((config["run_schema"], config["limit_usd"]), ("v10", 0.5))
                self.assertEqual(json.loads((overlay / "ledger.jsonl").read_text())["proof_id"], "p1")
            self.assertNotIn("run_schema", json.loads((run / "run-config.json").read_text()))
