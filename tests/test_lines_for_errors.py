import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign, ideas


class LinesForErrorTests(unittest.TestCase):
    def test_broken_log_is_recorded_and_reply_survives(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            with patch.object(ideas, "sync", side_effect=ValueError("bad row")):
                actor, lines = ideas.lines_for(directory, "worker-1", {})
            self.assertEqual((actor, lines), ("sol", []))
            (row,) = [json.loads(line) for line in (directory / "ledger.jsonl").read_text().splitlines()]
            self.assertEqual(row["kind"], "lines_error")
            self.assertEqual((row["error_type"], row["message"], row["actor"]), ("ValueError", "bad row", "worker-1"))
