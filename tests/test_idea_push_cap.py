"""Attempt-log lines the per-turn cap holds back stay unsent and arrive on the next turn."""

import unittest

from arena import ideas
from tests.test_ideas import row


class PushCapTests(unittest.TestCase):
    def test_lines_over_the_cap_stay_unsent_until_a_later_turn(self):
        rows = [row(n, job="job2", role="family") for n in range(1, 6)]
        state: dict = {}
        first = ideas.push(rows, "tokens", "job1", state)
        self.assertTrue(first[-1].startswith("+3 more"))
        held = set(state["last"]["more"])
        self.assertTrue(held)
        self.assertTrue(held.isdisjoint(state["sent"]))
        self.assertLess(state["cursor"], 5)
        second = ideas.push(rows, "tokens", "job1", state)
        self.assertEqual(len(second), len(held))
        self.assertTrue(held <= set(state["sent"]))
        self.assertEqual(ideas.push(rows, "tokens", "job1", state), [])


if __name__ == "__main__":
    unittest.main()
