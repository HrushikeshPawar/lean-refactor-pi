"""Board repairs: structures by measured signature, live island lines, per-goal merge view, complementary merge gaps."""

import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign, ideas, orchestration, reply, steps, text, tools
from tests.test_idea_board import attempt, board_of, delegation
from tests.test_idea_gap_start import gap
from tests.test_tools_compile import CascadeCase

CLOSED = {"closed": True, "verified": True}


def shape(proof: str) -> str:
    return ideas.shape_of(steps.split_steps(proof))[0]


class SignatureTests(unittest.TestCase):
    A = "theorem t : P := by\n  have h : Q := by\n    simp\n  rcases h with h | h\n  · simp\n  · ring\n  exact foo"
    SAME = "theorem t : P := by\n  have k : R := by\n    omega\n  rcases k with a | b\n  · exact x\n  · exact y\n  exact bar"
    MORE_BRANCHES = "theorem t : P := by\n  have h : Q := by\n    simp\n  rcases h with h | h\n  · simp\n  · ring\n  · ring\n  exact foo"
    OTHER = "theorem t : P := by\n  have h : Q := by\n    simp\n  calc P = P := rfl\n    _ = P := rfl"

    def test_structural_heads_make_the_structure_and_detail_does_not(self):
        self.assertEqual(ideas.shape_of(steps.split_steps(self.A))[1], "claim")
        self.assertEqual(shape(self.A), shape(self.SAME))
        self.assertEqual(shape(self.A), shape(self.MORE_BRANCHES))  # branch count and closers are detail
        self.assertNotEqual(shape(self.A), shape(self.OTHER))


class BuiltRowTests(CascadeCase):
    def test_a_built_row_carries_the_signature_of_its_proof_and_equal_proofs_share_it(self):
        from arena.run_control import committed_operation_ids

        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  ring", "by\n  simp\n  omega", "by\n  constructor\n  trivial"], "idea": "A"})
        events = campaign.events(self.directory)
        rows, _jobs = ideas.snapshot(events, campaign._proof_reader(self.directory), committed_operation_ids(self.directory))
        self.assertEqual({row["shape_text"] for row in rows}, {"", "constructor"})  # the two simp drafts share one
        self.assertEqual(len({row["shape"] for row in rows}), 2)
        self.assertTrue(all(isinstance(row["goals"], dict) for row in rows))


class CoveredTests(unittest.TestCase):
    def test_covered_lists_one_entry_per_signature_and_never_a_structure_without_a_compile(self):
        published = [delegation("jf", "family", "mine", 1.0)]
        rows = [
            attempt(1, idea="portfolio", ts=2.0, score=60.0, shape="X", shape_text="have>simp", **CLOSED),
            attempt(2, idea="joint-cases", ts=3.0, score=70.0, shape="X", shape_text="have>simp", **CLOSED),
            attempt(3, idea="ghost", ts=4.0, shape="Y", shape_text="calc", closed=False, verified=False, score=None,
                    outcome="unknown identifier"),
            attempt(4, "job1", ts=5.0, score=40.0, shape="Z", shape_text="exact", **CLOSED),
        ]
        board = board_of(published, rows)
        role, lines = ideas.lines_from(board, rows, ideas.job_table(published), "actor-jf", {})
        self.assertEqual(role, "family")
        self.assertIn("Structures already compiled: portfolio (n2)", lines)
        self.assertFalse(any("ghost" in line or "joint-cases" in line for line in lines))


def _island(extra=(), delegate="family"):
    published = [delegation("jf", delegate, "mine", 1.0)]
    top = attempt(1, idea="trunk", ts=2.0, score=80.0, node="nA", proof="pA", shape="X", shape_text="have", tokens=100, hb=900, **CLOSED)
    return published, [top, *extra]


class IslandLineTests(unittest.TestCase):
    def read(self, published, rows, state, actor="actor-jf"):
        return ideas.lines_from(board_of(published, rows), rows, ideas.job_table(published), actor, state)[1]

    def test_the_line_is_resent_when_either_side_changes_and_not_otherwise(self):
        own = attempt(2, "job1", ts=3.0, score=50.0, node="n2", shape="Y", shape_text="calc", **CLOSED)
        published, rows = _island([own])
        state: dict = {}
        first = self.read(published, rows, state)
        self.assertIn("Your line: n2 50.0; run best on that measure: nA 80.0", first)
        self.assertFalse([line for line in self.read(published, rows, state) if line.startswith("Your line")])
        better = attempt(3, idea="trunk", ts=4.0, score=90.0, node="nB", shape="X", shape_text="have", **CLOSED)
        again = self.read(published, [*rows, better], state)
        self.assertIn("Your line: n2 50.0; run best on that measure: nB 90.0", again)
        mine = attempt(4, "job1", ts=5.0, score=60.0, node="n4", shape="Y", shape_text="calc", **CLOSED)
        self.assertIn("Your line: n4 60.0; run best on that measure: nB 90.0", self.read(published, [*rows, better, mine], state))

    def test_token_and_heartbeat_islands_compare_on_their_own_measure(self):
        own = attempt(2, "job1", ts=3.0, score=50.0, node="n2", shape="Y", shape_text="calc", tokens=120, hb=500, **CLOSED)
        for role, expect in (("tokens", "Your line: n2 120 tok; run best on that measure: nA 100 tok"),
                             ("heartbeats", "Your line: n2 500 HB; run best on that measure: n2 500 HB")):
            published, rows = _island([own], role)
            self.assertIn(expect, self.read(published, rows, {}))

    def test_an_exhausted_line_is_named_once_with_the_winner_and_clears_on_a_gain(self):
        limit = text.numbers()["island_exhausted_attempts"]
        published, rows = _island([attempt(2, "job1", ts=3.0, score=50.0, node="n2", shape="Y", shape_text="calc", **CLOSED)])
        stale = [attempt(10 + n, "job1", ts=4.0 + n, score=40.0, node=f"n{10 + n}", shape="Y", shape_text="calc", **CLOSED)
                 for n in range(limit - 1)]
        state: dict = {}
        self.assertFalse([line for line in self.read(published, [*rows, *stale], state) if line.startswith("No gain")])
        stale.append(attempt(30, "job1", ts=20.0, score=41.0, node="n30", shape="Y", shape_text="calc", **CLOSED))
        lines = self.read(published, [*rows, *stale], state)
        self.assertIn(f"No gain on your line in {limit} attempts in a row. Winning on that measure: trunk, nA 80.0", lines)
        stale.append(attempt(31, "job1", ts=21.0, score=41.0, node="n31", shape="Y", shape_text="calc", **CLOSED))
        self.assertFalse([line for line in self.read(published, [*rows, *stale], state) if line.startswith("No gain")])
        stale.append(attempt(32, "job1", ts=22.0, score=55.0, node="n32", shape="Y", shape_text="calc", **CLOSED))
        gained = self.read(published, [*rows, *stale], state)
        self.assertFalse([line for line in gained if line.startswith("No gain")])
        self.assertIn("Your line: n32 55.0; run best on that measure: nA 80.0", gained)

    def test_a_family_island_with_no_attempt_gets_no_line(self):
        published, rows = _island()
        self.assertEqual([line for line in self.read(published, rows, {}) if line.startswith("Your line")], [])


def _costs(table):
    return lambda proof: [{"step": step, "tokens": tokens, "heartbeats": beats, "points": 1.0}
                          for step, (tokens, beats) in table[proof].items()]


def _pair(second_costs, extra=()):
    base = attempt(1, idea="trunk", ts=2.0, score=80.0, node="nA", proof="pA", shape="A", shape_text="have>rcases2>simp",
                   goals={"s1": "g1", "s2": "g2"}, **CLOSED)
    other = attempt(2, "job1", ts=3.0, score=60.0, node="nB", proof="pB", shape="B", shape_text="calc>exact",
                    goals={"s1": "g1", "s2": "g2"}, **CLOSED)
    published = [delegation("jf", "family", "alt", 1.0), delegation("jm", "merge", "combine", 1.0)]
    rows = [base, other, *extra]
    costs = _costs({"pA": {"s1": (30, 900), "s2": (10, 300)}, "pB": second_costs,
                    "pC": {"s1": (28, 880), "s2": (40, 100)}})
    return published, rows, costs


COMPLEMENTARY = {"s1": (10, 500), "s2": (10, 900)}  # cheaper on goal 1, dearer on goal 2
ONE_SIDED = {"s1": (10, 500), "s2": (10, 300)}


class MergeTests(unittest.TestCase):
    def merge_lines(self, table):
        published, rows, costs = _pair(table)
        board = board_of(published, rows)
        return ideas.lines_from(board, rows, ideas.job_table(published), "actor-jm", {}, costs)[1]

    def test_the_merge_view_is_per_goal_with_one_take_line_and_no_trivial_list(self):
        lines = self.merge_lines(COMPLEMENTARY)
        self.assertEqual(lines[0], "Base trunk nA; take s1 from alt nB (saves 20 tok / 400 HB)")
        self.assertEqual(lines[1], "Goal of s1 in nA: alt nB closes it as s1 (saves 20 tok / 400 HB)")
        self.assertEqual(len(lines), 2)
        self.assertFalse(any("cheapest steps" in line for line in lines))

    def test_goals_match_by_goal_text_not_step_number(self):
        published, rows, costs = _pair({"s1": (10, 900), "s2": (5, 100)})
        rows[1]["goals"] = {"s1": "g2", "s2": "g1"}  # the other node closes goal 1 as its s2
        lines = ideas.lines_from(board_of(published, rows), rows, ideas.job_table(published), "actor-jm", {}, costs)[1]
        self.assertIn("Base trunk nA; take s1 from alt nB (saves 25 tok / 800 HB)", lines)

    def test_a_difference_below_the_margin_is_not_listed(self):
        small = {"s1": (28, 880), "s2": (10, 300)}
        self.assertEqual(self.merge_lines(small), [])


class MergeGapTests(unittest.TestCase):
    def gaps(self, table, extra=()):
        published, rows, costs = _pair(table, extra)
        return ideas.board_gaps(board_of(published, rows), rows, costs), rows

    def test_complementary_lines_make_a_merge_gap_anchored_on_the_run_best(self):
        found, _ = self.gaps(COMPLEMENTARY)
        (merge,) = [item for item in found if item["kind"] == "merge"]
        self.assertEqual(merge["proofs"], ["pA", "pB"])

    def test_two_closed_lines_where_one_is_cheaper_everywhere_are_not_a_merge_gap(self):
        self.assertEqual([item for item in self.gaps(ONE_SIDED)[0] if item["kind"] == "merge"], [])

    def test_no_costs_no_merge_gap(self):
        published, rows, _ = _pair(COMPLEMENTARY)
        self.assertEqual([item for item in ideas.board_gaps(board_of(published, rows), rows) if item["kind"] == "merge"], [])

    def test_the_most_different_complementary_line_is_chosen_and_a_combined_pair_is_done(self):
        close = attempt(3, "job1", ts=4.0, score=65.0, node="nC", proof="pC", shape="C", shape_text="have>rcases2>exact",
                        goals={"s1": "g1", "s2": "g2"}, **CLOSED)
        found, rows = self.gaps(COMPLEMENTARY, [close])
        (merge,) = [item for item in found if item["kind"] == "merge"]
        self.assertEqual(merge["proofs"], ["pA", "pB"])  # calc>exact differs most from have>rcases2>simp
        rows.append(attempt(4, "job1", ts=5.0, score=85.0, node="nD", proof="pD", shape="D", shape_text="x",
                            **{**CLOSED, "from": ["pA", "pB"]}))
        published, _, costs = _pair(COMPLEMENTARY)
        again = ideas.board_gaps(board_of(published, rows), rows, costs)
        (merge,) = [item for item in again if item["kind"] == "merge"] or [{"proofs": None}]
        self.assertNotEqual(merge["proofs"], ["pA", "pB"])


class QuietTests(unittest.TestCase):
    def start(self, spent):
        patches = [
            patch.object(orchestration, "_run_status", return_value="running"),
            patch.object(ideas, "gaps", return_value=[gap("merge", proofs=["pA", "pB"])]),
            patch.object(ideas, "sol_requests", return_value=99),
            patch.object(orchestration, "_first_delegations", return_value={}),
            patch.object(orchestration, "_slot_open", return_value=True),
            patch.object(orchestration, "_merge_live", return_value=False),
            patch.object(orchestration, "proof_nodes", return_value={
                "pA": type("N", (), {"proof_id": "pA", "id": "nA"}), "pB": type("N", (), {"proof_id": "pB", "id": "nB"})}),
            patch.object(orchestration, "_merge_auto_task", return_value="merge"),
            patch.object(orchestration, "delegate", return_value={"ok": True, "job_id": "j9"}),
            patch.object(reply, "mark_gap_acted"),
            patch.object(campaign, "_append"),
            patch.object(orchestration.run_control, "read_state", return_value={"total": spent, "limit_usd": "2.50"}),
        ]
        mocks = [item.start() for item in patches]
        self.addCleanup(lambda: [item.stop() for item in patches])
        orchestration.start_gap(Path("/tmp/run-q"), "opener")
        return mocks[8]

    def test_no_gap_job_starts_past_the_quiet_fraction_of_the_limit(self):
        fraction = text.numbers()["gap_quiet_fraction"]
        self.start(str(2.5 * fraction + 0.01)).assert_not_called()

    def test_a_merge_gap_starts_on_the_proofs_read_at_spawn_below_it(self):
        delegate = self.start("1.0")
        self.assertEqual(delegate.call_args.kwargs["anchor"], {"nodes": ["nA", "nB"]})
