"""Whole-proof drafts are structures: labelled by the compile move, named in the digest, kept out of step streaks."""

import unittest

from arena import ideas, text
from tests.test_ideas import row


class StructureTests(unittest.TestCase):
    def test_a_whole_proof_draft_is_a_structure_labelled_by_its_move(self):
        rows = [
            row(1, sig=None, harness=False, kind="edited_from", move="close the branches"),
            row(2, sig=None, harness=True, kind="salvaged_from", move="keep"),
            row(3, sig="h|a|b", kind="edited_from"),
        ]
        ideas._mark_structures(rows)
        self.assertEqual([item["kind"] for item in rows], ["structure", "salvaged_from", "edited_from"])
        self.assertEqual(rows[0]["move"], "close the branches")

    def test_the_digest_names_each_structure_by_its_best_and_its_attempts(self):
        rows = [
            row(1, sig=None, kind="structure", move="close the branches", score=40.0),
            row(2, sig=None, kind="structure", move="close the branches", score=48.6),
            row(3, sig=None, kind="structure", move="", score=90.0),
        ]
        state: dict = {}
        self.assertEqual(ideas.digest(rows, {}, state), ["structure close the branches: best 48.6, 2 attempts"])
        self.assertEqual(ideas.digest(rows, {}, state), [])
        grown = [*rows, row(4, sig=None, kind="structure", move="close the branches", score=10.0)]
        self.assertEqual(ideas.digest(grown, {}, state), ["structure close the branches: best 48.6, 3 attempts"])

    def test_structure_rows_are_excluded_from_a_step_streak(self):
        limit = text.numbers()["stall_same_step"]
        structures = [row(n, sig=None, kind="structure", move="whole", win=False, status="failed", pstep="s1")
                      for n in range(1, limit + 1)]
        self.assertIsNone(ideas.stall(structures, "job1"))


if __name__ == "__main__":
    unittest.main()
