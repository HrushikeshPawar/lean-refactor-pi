"""Wins and dead ends reach trim and merge. Islands hear the structure labels already tried."""

import unittest

from arena import ideas
from tests.test_ideas import row


def _win() -> dict:
    return row(1, job="job2", move="apply on n31 and n7", sig="x")


def _dead() -> list[dict]:
    return [row(n, sig="dead", win=False, closed=False, status="dead", outcome="unsolved goals", job="job2",
                dead_trigger=n == 3) for n in range(1, 4)]


class PushRoutingTests(unittest.TestCase):
    def test_wins_and_dead_ends_reach_only_trim_and_merge(self):
        for role in ("trim", "merge"):
            lines = ideas.push([_win()], role, "job1", {})
            self.assertTrue(any(line.startswith("Worked for another actor") for line in lines))
            self.assertTrue(any(line.startswith("Dead end") for line in ideas.push(_dead(), role, "job9", {})))
        for role in ("tokens", "heartbeats", "family", "proof", "step"):
            self.assertFalse(any(line.startswith("Worked for another actor") for line in ideas.push([_win()], role, "job1", {})))
            self.assertFalse(any(line.startswith("Dead end") for line in ideas.push(_dead(), role, "job9", {})))

    def test_islands_hear_the_structure_labels_once_and_again_when_one_is_added(self):
        structures = [
            row(1, sig=None, kind="structure", move="close the branches"),
            row(2, sig=None, kind="structure", move="close the branches"),
            row(3, sig=None, kind="structure", move="split the cases"),
        ]
        state: dict = {}
        self.assertEqual(ideas.push(structures, "tokens", "job1", state),
                         ["Structures tried: close the branches, split the cases"])
        self.assertEqual(ideas.push(structures, "tokens", "job1", state), [])
        grown = [*structures, row(4, sig=None, kind="structure", move="a third shape")]
        self.assertEqual(ideas.push(grown, "heartbeats", "job1", {}),
                         ["Structures tried: close the branches, split the cases, a third shape"])
        self.assertEqual(ideas.push(structures, "family", "job1", {}),
                         ["Structures tried: close the branches, split the cases"])
        empty: dict = {}
        self.assertEqual(ideas.push([], "tokens", "job1", empty), ["Structures tried: none"])
        self.assertEqual(ideas.push([], "tokens", "job1", empty), [])
        self.assertEqual(ideas.push(structures, "proof", "job1", {}), [])
        self.assertEqual(ideas.push(structures, "step", "job1", {}), [])
        self.assertEqual(ideas.push(structures, "trim", "job1", {}), [])


if __name__ == "__main__":
    unittest.main()
