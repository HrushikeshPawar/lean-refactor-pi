"""Drafts filed by one compile count as one failure toward a dead end."""

import unittest
from types import SimpleNamespace

from arena import ideas
from tests.test_ideas import row


def failed(n: int, call: str) -> dict:
    return row(n, sig="same", win=False, status="", closed=False, outcome="unsolved goals",
               d_tokens=None, d_hb=None, step_hb=None, call=call)


class SiblingFailureTests(unittest.TestCase):
    def nodes(self):
        return {f"p{n}": SimpleNamespace(id=f"n{n}", proof_id=f"p{n}", verified=False, score=None) for n in range(1, 4)}

    def test_sibling_drafts_of_one_compile_count_as_one_failure(self):
        same = [failed(n, "call-1") for n in range(1, 4)]
        ideas._statuses(same, self.nodes(), {})
        self.assertEqual([item["status"] for item in same], ["failed", "failed", "failed"])
        self.assertEqual([item["dead_trigger"] for item in same], [False, False, False])

    def test_separate_compiles_of_the_same_change_still_reach_a_dead_end(self):
        separate = [failed(n, f"call-{n}") for n in range(1, 4)]
        ideas._statuses(separate, self.nodes(), {})
        self.assertEqual([item["status"] for item in separate], ["dead", "dead", "dead"])
        self.assertEqual([item["dead_trigger"] for item in separate], [False, False, True])

    def test_inner_calls_of_one_run_are_one_call_but_separate_runs_are_not(self):
        same = [failed(n, f"t1-c{n}") for n in range(1, 4)]
        ideas._statuses(same, self.nodes(), {})
        self.assertEqual([item["dead_trigger"] for item in same], [False, False, False])
        split = [failed(1, "t1-c0"), failed(2, "t1-c1"), failed(3, "t2-c0"), failed(4, "t3-c0")]
        nodes = {**self.nodes(), "p4": SimpleNamespace(id="n4", proof_id="p4", verified=False, score=None)}
        ideas._statuses(split, nodes, {})
        self.assertEqual([item["dead_trigger"] for item in split], [False, False, False, True])


if __name__ == "__main__":
    unittest.main()
