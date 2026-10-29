"""Showing a card puts a card_shown row in the run's ledger."""

import json
import tempfile
import unittest
from pathlib import Path

from arena import patterns


class CardShownTests(unittest.TestCase):
    def test_remember_writes_a_row(self):
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            patterns._remember(directory, "a1", ["S76-choose-then-subst"], "pushed", "n3")
            row = json.loads((directory / "ledger.jsonl").read_text().splitlines()[-1])
            self.assertEqual((row["kind"], row["actor"], row["card"], row["how"], row["best"]),
                             ("card_shown", "a1", "S76-choose-then-subst", "pushed", "n3"))
            self.assertTrue(row["ts"])
            self.assertEqual(patterns._load_seen(directory, "a1"), ["S76-choose-then-subst"])
