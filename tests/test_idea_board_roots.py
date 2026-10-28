"""Whole drafts filed as new roots are structure attempts on the board, and the gap line reads right without labels."""

from unittest.mock import patch

from arena import campaign, ideas, tools
from arena.run_control import committed_operation_ids
from tests.test_idea_board import attempt, board_of
from tests.test_tools_compile import CascadeCase


class RootDraftTests(CascadeCase):
    def board(self):
        events = campaign.events(self.directory)
        committed = committed_operation_ids(self.directory)
        rows, jobs = ideas.snapshot(events, campaign._proof_reader(self.directory), committed)
        published = ideas.committed_history(events, committed)
        return rows, ideas.derive(published, rows, jobs)

    def test_root_drafts_with_a_label_are_one_structure_attempt_and_set_the_trunk(self):
        with patch.dict("os.environ", {"ARENA_TOOL_CALL_ID": "fake-1-0"}):
            tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  ring", "by\n  trivial"], "idea": "A"})
        rows, board = self.board()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["kind"] == "structure" and r["sig"] is None and r["from"] == [] for r in rows))
        (idea,) = board["ideas"]
        self.assertEqual((idea["label"], idea["kind"], idea["attempts"]), ("A", "structure", 1))
        self.assertEqual({r["idea"] for r in rows}, {idea["id"]})
        self.assertFalse(board["unlabelled"])

    def test_the_trunk_is_the_structure_whose_root_draft_is_in_the_run_best_lineage(self):
        rows = [attempt(n, idea="A", call="c1", kept=True, ts=float(n)) for n in (1, 2)]
        board = board_of([], rows)
        self.assertEqual(board["trunk"], "I1")

    def test_unlabelled_root_drafts_open_the_unlabelled_idea_and_the_nudge_fires(self):
        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  trivial"]})
        _rows, board = self.board()
        self.assertTrue(board["unlabelled"])


class GapLineTests(CascadeCase):
    def lines(self, board):
        return [item[4] for item in ideas._sol_items(board, [], {}, None, None) if item[2].startswith("g:")]

    def test_no_structures_renders_no_empty_list(self):
        run = {"score": 70.0}
        board = board_of([], [])
        board.update(run=run, trunk=None)
        (line,) = self.lines(board)
        self.assertNotIn(": .", line)
        self.assertNotIn("trunk", line)

    def test_structures_without_a_trunk_do_not_name_one(self):
        published = [{"type": "delegation", "job_id": "ja", "scope": "island", "objective": None, "task": "x",
                      "worker_actor_id": "w", "ts": 1.0, "operation_id": "o"}]
        compiled = attempt(1, "job1", ts=2.0, closed=True, verified=False, score=None)
        board = board_of(published, [compiled])
        board["ideas"][0]["status"] = "parked"
        board.update(run={"score": 70.0}, trunk=None)
        (line,) = [text for text in self.lines(board) if "Tried so far" in text]
        self.assertNotIn("trunk", line)
