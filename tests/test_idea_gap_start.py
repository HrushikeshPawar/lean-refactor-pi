"""The harness starts a job for a portfolio gap Sol left unanswered for `gap_sol_turns` of its requests."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from arena import campaign, ideas, orchestration, reply, team_reply, text


def gap(kind="structure", shown=10, **fields):
    return {"kind": kind, "ideas": ["I1", "I2"], "labels": ["split cases", "symmetry"], "proofs": ["p1", "p2"],
            "since_ts": 1.0, "shown_at_sol_request": shown, "shown_ts": 5.0, "acted": False, **fields}


class GapStartTests(unittest.TestCase):
    def run_gap(self, found, requests=15, delegations=None, admit=True, slot=True, live_merge=False, spent="1.0"):
        self.state = {"acted": []}
        patches = [
            patch.object(orchestration, "_run_status", return_value="running"),
            patch.object(ideas, "gaps", return_value=found),
            patch.object(ideas, "sol_requests", return_value=requests),
            patch.object(orchestration, "_first_delegations", return_value=delegations or {}),
            patch.object(orchestration, "_can_admit_directly", return_value=admit),
            patch.object(orchestration, "_slot_open", return_value=slot),
            patch.object(orchestration, "_merge_live", return_value=live_merge),
            patch.object(orchestration, "proof_nodes", return_value={
                "p1": SimpleNamespace(proof_id="p1", id="n2"), "p2": SimpleNamespace(proof_id="p2", id="n5")}),
            patch.object(orchestration, "_merge_auto_task", return_value="merge n2, n5"),
            patch.object(orchestration, "delegate", return_value={"ok": True, "job_id": "j9"}),
            patch.object(reply, "mark_gap_acted", side_effect=lambda run, kind: self.state["acted"].append(kind)),
            patch.object(campaign, "_append"),
            patch.object(orchestration.run_control, "read_state", return_value={"total": spent, "limit_usd": "2.50"}),
        ]
        mocks = [item.start() for item in patches]
        self.addCleanup(lambda: [item.stop() for item in patches])
        self.delegate, self.ledger = mocks[9], mocks[11]
        return orchestration.start_gap(Path("/tmp/run-x"), "opener")

    def test_an_ignored_structure_gap_starts_a_family_island_with_the_labels_and_one_ledger_row(self):
        self.assertTrue(self.run_gap([gap()], requests=15)["ok"])
        kwargs = self.delegate.call_args.kwargs
        self.assertEqual((kwargs["scope"], kwargs.get("objective"), kwargs.get("anchor"), kwargs["creator"]),
                         ("island", None, None, "harness"))
        self.assertIn("split cases; symmetry", kwargs["task"])
        (row,) = [call.args[1] for call in self.ledger.call_args_list]
        self.assertEqual((row["kind"], row["gap"], row["ideas"], row["sol_requests"]), ("gap_start", "structure", ["I1", "I2"], 15))
        self.assertEqual(self.state["acted"], ["structure"])

    def test_nothing_starts_before_the_turns_pass_or_when_sol_answered(self):
        needed = text.numbers()["gap_sol_turns"]
        self.run_gap([gap()], requests=10 + needed - 1)
        self.delegate.assert_not_called()
        answered = {"j1": {"scope": "island", "ts": 6.0, "creator": None}}
        self.run_gap([gap()], requests=20, delegations=answered)
        self.delegate.assert_not_called()
        before = {"j1": {"scope": "island", "ts": 4.0}}  # delegated before the gap was shown: no answer
        self.run_gap([gap()], requests=20, delegations=before)
        self.delegate.assert_called_once()

    def test_no_free_slot_waits(self):
        self.assertIsNone(self.run_gap([gap()], admit=False))
        self.delegate.assert_not_called()
        self.assertEqual(self.state["acted"], [])

    def test_a_merge_gap_starts_the_merge_job_on_the_two_best_nodes(self):
        self.assertTrue(self.run_gap([gap("merge")])["ok"])
        kwargs = self.delegate.call_args.kwargs
        self.assertEqual((kwargs["scope"], kwargs["anchor"], kwargs["creator"]), ("merge", {"nodes": ["n2", "n5"]}, "harness"))
        self.run_gap([gap("merge")], slot=False)
        self.delegate.assert_not_called()

    def test_it_acts_once_per_occurrence(self):
        self.run_gap([gap(acted=False)])
        self.delegate.assert_called_once()
        self.run_gap([gap(acted=True)])
        self.delegate.assert_not_called()
        self.run_gap([gap(acted=False)])  # cleared and back: a new occurrence
        self.delegate.assert_called_once()

    def test_the_acted_mark_lives_in_sols_delivery_state_and_goes_with_the_gap(self):
        rows = [{"kind": "x"}]
        board = {"by_id": {"I1": {"label": "a", "best_row": {"proof": "p1"}}}}
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(ideas, "_snapshot", return_value=(rows, {}, board)), \
                patch.object(ideas, "board_gaps", return_value=[{"kind": "structure", "ideas": ["I1"]}]):
            directory = Path(temporary)
            state = {"actors": {"sol": {"ideas": {"gaps": {"structure": {"since_ts": 2.0, "shown": 3, "shown_ts": 4.0,
                                                                         "acted": True}}}}}}
            (directory / reply.DELIVERY_FILE).write_text(json.dumps(state))
            (found,) = ideas.gaps(directory)
            self.assertEqual((found["acted"], found["labels"], found["shown_ts"]), (True, ["a"], 4.0))

    def test_sol_is_told_when_the_harness_starts_a_family_island(self):
        with patch.object(orchestration, "harness_islands", return_value=[{"job_id": "j9", "label": "job4"}]), \
                patch.object(orchestration, "merge_jobs", return_value=[]), \
                patch.object(orchestration, "token_short", return_value=[]), \
                patch.object(ideas, "lines_for", return_value=("sol", [])):
            bucket: dict = {}
            kinds, lines = team_reply.notices(Path("/tmp/run-x"), bucket, None)
            self.assertEqual(kinds, ["gap_started"])
            self.assertIn("job4", lines[0])
            self.assertEqual(team_reply.notices(Path("/tmp/run-x"), bucket, None), ([], []))


if __name__ == "__main__":
    unittest.main()
