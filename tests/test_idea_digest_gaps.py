"""A silent hypothesis and a best with no structure challenger each add one digest line, once."""

import unittest
from unittest.mock import patch

from arena import ideas, text
from tests.test_ideas import HYP, hyp_jobs, row


class DigestGapTests(unittest.TestCase):
    def test_a_hypothesis_with_no_compiled_attempt_is_named_once_after_the_wait(self):
        wait = text.numbers()["hyp_silent_minutes"] * 60
        jobs = hyp_jobs({**HYP, "ts": 1_000.0})
        with patch("arena.ideas.time.time", return_value=1_000.0 + wait - 1):
            self.assertEqual(ideas.digest([], jobs, {}), [])
        state: dict = {}
        with patch("arena.ideas.time.time", return_value=1_000.0 + wait + 90):
            self.assertEqual(ideas.digest([], jobs, state), ["H1 (token island): no compiled attempt yet, 5 min"])
            self.assertEqual(ideas.digest([], jobs, state), [])
            tried = ideas.digest([row(1, hyp="H1")], jobs, {})
        self.assertNotIn("no compiled attempt yet", " ".join(tried))

    def test_the_digest_says_when_the_best_has_no_structure_challenger(self):
        best = row(1, score=80.0, node="n1")
        state: dict = {}
        self.assertEqual(ideas.digest([best], {}, state), [
            "No structure hypothesis is open, and the best has no structure challenger.",
        ])
        self.assertEqual(ideas.digest([best], {}, state), [])
        unverified = row(1, verified=False, score=None, closed=False)
        self.assertEqual(ideas.digest([unverified], {}, {}), [])
        challenger = row(2, sig=None, kind="structure", move="other shape", node="n2", score=10.0)
        self.assertNotIn("no structure challenger", " ".join(ideas.digest([best, challenger], {}, {})))
        open_hyp = {**HYP, "id": "H2", "expect": ""}
        attempt = row(3, sig=None, kind="structure", move="other shape", node="n1", hyp="H2",
                      win=False, closed=False, status="failed", d_tokens=None, d_hb=None, step_hb=None, score=None)
        self.assertNotIn("no structure challenger", " ".join(ideas.digest([best, attempt], hyp_jobs(HYP, open_hyp), {})))

    def test_the_gap_line_returns_after_the_gap_clears(self):
        best = row(1, score=80.0, node="n1")
        challenger = row(2, sig=None, kind="structure", move="other shape", node="n2", score=10.0)
        state: dict = {}
        says = lambda rows: "no structure challenger" in " ".join(ideas.digest(rows, {}, state))
        self.assertTrue(says([best]))
        self.assertFalse(says([best]))
        self.assertFalse(says([best, challenger]))
        self.assertTrue(says([best]))
        self.assertFalse(says([best]))


if __name__ == "__main__":
    unittest.main()
