import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign, tools


class RejectedCallsLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        patcher = patch.object(campaign, "RUNS_ROOT", Path(self.temporary.name) / "runs")
        patcher.start()
        self.addCleanup(patcher.stop)
        campaign.run_dir("m").mkdir(parents=True)

    def rows(self) -> list[dict]:
        file = campaign.run_dir("m") / "ledger.jsonl"
        return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []

    def test_unknown_argument_leaves_one_row(self):
        request = {"drafts": ["x"], "move_ok": True}
        result = tools.compile_tool("T", "m", request)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "unknown_argument")
        (row,) = self.rows()
        self.assertEqual((row["kind"], row["tool"], row["code"]), ("rejected", "compile", "unknown_argument"))
        self.assertEqual(row["arguments"], request)
        self.assertEqual(row["reason"], "move_ok")
        self.assertEqual(row["actor"], "sol")

    def test_bad_anchor_leaves_one_row(self):
        request = {"replacement": "exact rfl", "at": "nowhere"}
        result = tools.scratch_tool("T", "m", request)
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "bad_anchor")
        (row,) = self.rows()
        self.assertEqual((row["kind"], row["tool"], row["code"]), ("rejected", "scratch", "bad_anchor"))
        self.assertEqual(row["arguments"], request)
