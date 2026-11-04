import unittest
from types import SimpleNamespace
from unittest.mock import patch

from arena import campaign


def cell(proof_id, heartbeats):
    return SimpleNamespace(node=SimpleNamespace(proof_id=proof_id, status="closed", origin="model", heartbeats=heartbeats))


class ProfileJobTests(unittest.TestCase):
    def test_nodes_far_above_the_run_best_are_not_profiled(self):
        cells = [cell("heavy", 3_200_000), cell("best", 25_000), cell("near", 29_000)]
        with patch.object(campaign, "archive", return_value=cells):
            jobs = campaign._profile_jobs([], None)
        self.assertEqual([node.proof_id for node in jobs], ["best", "near"])

    def test_run_best_profile_runs_ahead_of_step_goals_and_salvage(self):
        order = ("full", "salvage", "assembly", "step_goals", "profiles")
        jobs = [SimpleNamespace(proof_id="other"), SimpleNamespace(proof_id="best")]
        self.assertEqual(campaign._best_profile_first(order, jobs, "best"),
                         ("full", "profiles", "salvage", "assembly", "step_goals"))
        self.assertEqual(jobs[0].proof_id, "best")
        self.assertEqual(campaign._best_profile_first(order, jobs, "gone"), order)
