import unittest
import unittest.mock

from arena import context, reply
from arena.case_bodies import case_bodies
from arena.scoring import exchange_rates

DUP = """theorem t : P := by
  intro x
  cases x
  · obtain ⟨u, hu⟩ := foo
    exact hu
  · obtain ⟨v, hv⟩ := foo
    exact hv
  case c a b ha hb =>
    obtain ⟨w, hw⟩ := foo
    exact hw
  case d a ha =>
    exact bar
"""


class CaseBodies(unittest.TestCase):
    def test_counts_branches_and_distinct_after_hypothesis_names(self):
        self.assertEqual(case_bodies(DUP), (4, 3, 2))

    def test_mirrored_branches_at_different_depths_do_the_same(self):
        mirror = """theorem t : P := by
  cases h
  case a ha =>
    cases g with
    | b => exact ⟨_, ha, .mk_b⟩
    | c => obtain ⟨x, rfl⟩ := Foo_bar ha
  case b.a hb ha => exact ⟨_, .mk_b, ha⟩
  case c.a hc => obtain ⟨y, rfl⟩ := Foo_bar hc
"""
        count, distinct, kinds = case_bodies(mirror)
        self.assertEqual((count, distinct), (5, 5))
        self.assertEqual(kinds, 3)
        shown = reply._line_cost_lines({"line_costs": {"case_bodies": [count, distinct, kinds]}})
        self.assertTrue(any("tactics and named facts: 3" in line for line in shown))

    def test_no_cases_no_figure(self):
        self.assertEqual(case_bodies("theorem t : P := by\n  simp\n"), (0, 0, 0))

    def test_reply_shows_figure_only_when_duplicated(self):
        shown = reply._line_cost_lines({"line_costs": {"case_bodies": [4, 3, 2]}})
        self.assertTrue(any("4" in line and "distinct: 3" in line for line in shown))
        self.assertEqual(reply._line_cost_lines({"line_costs": {"case_bodies": [3, 3, 3]}}), [])


class AxisLine(unittest.TestCase):
    def test_packet_scoring_states_the_exchange(self):
        rates = {
            "points_per_token": 0.082,
            "points_per_100_heartbeats": 2.41,
            "points_per_lost_version": 33.33,
            "reference_tokens": 400,
            "reference_heartbeats": 1400,
            "heartbeats_per_token": 3.4,
        }
        text = "\n".join(context._scoring_lines(rates))
        self.assertIn("one token is worth 3.4 heartbeats", text)

    def test_exchange_ratio_is_heartbeats_over_tokens(self):
        with unittest.mock.patch("arena.scoring.reference", return_value=(400, 1400)):
            self.assertEqual(exchange_rates("x", 3)["heartbeats_per_token"], 3.5)


if __name__ == "__main__":
    unittest.main()
