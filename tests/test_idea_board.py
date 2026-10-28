"""The idea board: ideas derived from the history, their statuses, the per-role views, delivery and gaps."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import ideas, reply, text, tools
from tests.test_ideas import row
from tests.test_tools_compile import CascadeCase


def delegation(job: str, role: str, task: str, ts: float, operation: str | None = None) -> dict:
    scope, objective = {"tokens": ("island", "tokens"), "heartbeats": ("island", "heartbeats"), "family": ("island", None),
                        "trim": ("trim", None), "merge": ("merge", None), "step": ("step", None)}[role]
    return {"type": "delegation", "job_id": job, "scope": scope, "objective": objective, "task": task,
            "worker_actor_id": f"actor-{job}", "ts": ts, "operation_id": operation or f"op-{job}"}


def attempt(n: int, job: str | None = None, call: str | None = None, idea: str = "", **fields) -> dict:
    """A model attempt row: a worker's when `job` (the label, jobN) is given, else Sol's."""
    return row(n, job=job, actor=f"actor-{job}" if job else "sol", call=call or f"call-{n}", idea_ref=idea, sig=None,
               kind="structure", win=False, status="failed", settled=True, **fields)


def board_of(published: list[dict], rows: list[dict]) -> dict:
    return ideas.derive(published, rows, ideas.job_table(published))


class AttachmentTests(unittest.TestCase):
    def test_a_delegation_opens_an_idea_and_a_worker_attempt_without_idea_lands_on_it(self):
        published = [delegation("ja", "tokens", "fewer branches", 1.0)]
        rows = [attempt(1, "job1", ts=2.0, closed=False, verified=False, score=None, tokens=None, hb=None)]
        board = board_of(published, rows)
        (idea,) = board["ideas"]
        self.assertEqual((idea["id"], idea["kind"], idea["label"], idea["owner"], idea["measure"]),
                         ("I1", "structure", "fewer branches", "job1", "tokens"))
        self.assertEqual((rows[0]["idea"], idea["attempts"]), ("I1", 1))

    def test_role_decides_kind_and_measure(self):
        kinds = {role: board_of([delegation("j", role, "x", 1.0)], [])["ideas"][0]
                 for role in ("tokens", "heartbeats", "family", "trim", "merge", "step")}
        self.assertEqual({role: (idea["kind"], idea["measure"]) for role, idea in kinds.items()}, {
            "tokens": ("structure", "tokens"), "heartbeats": ("structure", "heartbeats"), "family": ("structure", "score"),
            "trim": ("tighten", "score"), "merge": ("merge", "score"), "step": ("step", "score")})

    def test_a_message_opens_a_new_idea_or_switches_to_an_id_and_later_attempts_follow(self):
        published = [
            delegation("ja", "family", "first line", 1.0),
            {"type": "job_message", "job_id": "ja", "text": "try the other shape", "disposition": "sent", "ts": 3.0,
             "idea": "new", "operation_id": "m1"},
            {"type": "job_message", "job_id": "ja", "text": "back", "disposition": "sent", "ts": 5.0, "idea": "I1"},
            {"type": "job_message", "job_id": "ja", "text": "plain", "disposition": "sent", "ts": 7.0},
        ]
        rows = [attempt(n, "job1", ts=ts) for n, ts in ((1, 2.0), (2, 4.0), (3, 6.0), (4, 8.0))]
        board = board_of(published, rows)
        self.assertEqual([item["idea"] for item in rows], ["I1", "I2", "I1", "I1"])
        self.assertEqual(board["by_id"]["I2"]["label"], "try the other shape")
        self.assertEqual(board["operations"]["m1"], "I2")

    def test_sol_names_an_id_or_a_label_else_keeps_its_last_idea(self):
        rows = [attempt(1, idea="two shapes", ts=1.0), attempt(2, ts=2.0), attempt(3, idea="two shapes", ts=3.0),
                attempt(4, idea="other", ts=4.0), attempt(5, idea="I1", ts=5.0), attempt(6, ts=6.0)]
        board = board_of([], rows)
        self.assertEqual([item["idea"] for item in rows], ["I1", "I1", "I1", "I2", "I1", "I1"])
        self.assertFalse(board["unlabelled"])

    def test_sols_first_unlabelled_draft_opens_an_unlabelled_idea_and_flags_it_once(self):
        rows = [attempt(1, ts=1.0), attempt(2, ts=2.0)]
        board = board_of([], rows)
        self.assertEqual(([item["idea"] for item in rows], board["by_id"]["I1"]["unlabelled"], board["unlabelled"]),
                         (["I1", "I1"], True, True))
        state: dict = {}
        first = ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1]
        self.assertTrue(any("carry no label" in line for line in first))
        second = ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1]
        self.assertFalse(any("carry no label" in line for line in second))

    def test_one_compile_call_is_one_attempt_however_many_drafts_or_inner_calls(self):
        board = board_of([], [attempt(1, call="t1", idea="a", ts=1.0), attempt(2, call="t1", ts=1.0), attempt(3, call="t1", ts=1.0)])
        self.assertEqual(board["ideas"][0]["attempts"], 1)
        inner = board_of([], [attempt(n, call=f"t2-c{n}", idea="a", ts=float(n)) for n in (1, 2, 3)])
        self.assertEqual(inner["ideas"][0]["attempts"], 1)
        apart = board_of([], [attempt(n, call=f"t{n}-c0", idea="a", ts=float(n)) for n in (1, 2, 3)])
        self.assertEqual(apart["ideas"][0]["attempts"], 3)

    def test_scratch_and_rejected_calls_attach_and_count(self):
        published = [
            delegation("ja", "step", "rework s2", 1.0),
            {"kind": "scratch", "phase": "accepted", "tool_call_id": "c1", "actor_id": "actor-ja", "job_id": "ja", "ts": 2.0},
            {"kind": "scratch", "phase": "accepted", "tool_call_id": "c2", "actor_id": "sol", "idea": "probe", "ts": 3.0},
            {"kind": "rejected", "tool": "compile", "actor": "sol", "arguments": {"drafts": ["x"], "idea": "probe"}, "ts": 4.0},
            {"kind": "rejected", "tool": "compile", "actor": "sol", "arguments": {"drafts": ["x"], "idea": "probe", "move_ok": 1},
             "ts": 5.0},
        ]
        board = board_of(published, [])
        self.assertEqual([(item["label"], item["attempts"]) for item in board["ideas"]], [("rework s2", 1), ("probe", 3)])
        self.assertEqual(board["by_id"]["I2"]["kind"], "step")  # the shape of the call that opened it

    def test_whole_proof_drafts_are_structure_attempts_and_never_a_dead_end(self):
        rows = [attempt(n, idea="shape", call=f"c{n}", closed=False, verified=False, score=None, tokens=None, hb=None,
                        outcome="unsolved goals", d_tokens=None, d_hb=None, step_hb=None) for n in range(1, 5)]
        board = board_of([], rows)
        from types import SimpleNamespace

        nodes = {f"p{n}": SimpleNamespace(id=f"n{n}", proof_id=f"p{n}", verified=False, score=None) for n in range(1, 5)}
        ideas._statuses(rows, nodes, {})
        self.assertEqual({item["status"] for item in rows}, {"failed"})
        self.assertFalse(any(item["dead_trigger"] for item in rows))
        self.assertEqual(board["ideas"][0]["kind"], "structure")
        self.assertEqual(board["ideas"][0]["attempts"], 4)

    def test_harness_rows_take_the_idea_of_their_first_source(self):
        rows = [attempt(1, idea="shape", ts=1.0), row(2, harness=True, sources=["p1"], sig=None, kind="salvaged_from")]
        board_of([], rows)
        self.assertEqual(rows[1]["idea"], "I1")


class StatusTests(unittest.TestCase):
    def standing(self, rows, published=None, **jobs):
        board = board_of(published or [], rows)
        return {item["id"]: item["status"] for item in board["ideas"]}

    def test_proposed_trying_promising_in_best_refuted_and_parked(self):
        limit = text.numbers()["idea_refuted_structure_attempts"]
        published = [delegation("ja", "family", "never tried", 1.0), delegation("jb", "family", "cancelled", 1.0),
                     {"type": "assignment_state", "job_id": "jb", "state": "cancelled", "ts": 9.0}]
        far = {"closed": True, "verified": True, "kept": False}
        rows = [
            attempt(1, "job2", ts=2.0, score=10.0, **far),                       # parked: its job was cancelled
            attempt(2, idea="trying", ts=3.0, score=20.0, **far),                # one try, far from the best
            attempt(3, idea="climbing", ts=4.0, score=20.0, **far),              # beats its own previous best
            attempt(4, idea="climbing", ts=5.0, score=30.0, **far),
            attempt(5, idea="best", ts=6.0, score=90.0, **{**far, "kept": True}),
            *[attempt(10 + n, idea="stuck", ts=10.0 + n, score=20.0, **far) for n in range(limit + 1)],
        ]
        status = self.standing(rows, published)
        names = {item["label"]: item["status"] for item in board_of(published, rows)["ideas"]}
        self.assertEqual(names, {"never tried": "proposed", "cancelled": "parked", "trying": "trying",
                                 "climbing": "promising", "best": "in_best", "stuck": "refuted"})
        self.assertEqual(len(status), 6)

    def test_an_idea_near_the_run_best_is_promising_and_a_gain_resets_the_refutation(self):
        points = text.numbers()["idea_promising_points"]
        closed = {"closed": True, "verified": True}
        rows = [attempt(1, idea="top", ts=1.0, score=90.0, **closed), attempt(2, idea="near", ts=2.0, score=90.0 - points, **closed)]
        self.assertEqual(self.standing(rows), {"I1": "promising", "I2": "promising"})
        limit = text.numbers()["idea_refuted_attempts"]
        gaining = [attempt(n, idea="g", ts=float(n), score=10.0 + n, **closed) for n in range(1, limit + 2)]
        self.assertEqual(self.standing([*gaining, attempt(30, idea="top", ts=30.0, score=90.0, **closed)])["I1"], "promising")

    def test_an_island_idea_is_measured_on_its_own_axis(self):
        published = [delegation("ja", "tokens", "fewer tokens", 1.0)]
        closed = {"closed": True, "verified": True, "score": 50.0}
        rows = [attempt(1, "job1", ts=2.0, tokens=100, **closed), attempt(2, "job1", ts=3.0, tokens=90, **closed)]
        (idea,) = board_of(published, rows)["ideas"]
        self.assertEqual((idea["best"], idea["status"]), (90, "promising"))


def _team(*extra):
    published = [delegation("jt", "trim", "tighten the best", 1.0), delegation("jk", "tokens", "fewer branches", 1.0),
                 delegation("jf", "family", "another family", 1.0), *extra]
    return published, ideas.job_table(published)


def _fixture_rows():
    closed = {"closed": True, "verified": True}
    return [
        attempt(1, idea="trunk shape", ts=10.0, score=60.0, tokens=300, hb=900, kept=True, new_best=True, best_ts=10.0, node="n1", **closed),
        attempt(2, "job2", ts=20.0, score=40.0, tokens=250, hb=1200, node="n2", **closed),
        attempt(3, "job3", ts=30.0, score=35.0, tokens=400, hb=800, node="n3", **closed),
        row(4, job="job1", actor="actor-jt", role="trim", ts=40.0, sig="h4|simp|simp only", score=62.0, closed=True, verified=True,
            kept=True, new_best=True, best_ts=40.0, node="n4", call="call-4", idea_ref="", settled=True, tokens=290, hb=880),
    ]


class ViewTests(unittest.TestCase):
    def view(self, actor, state=None):
        published, jobs = _team()
        rows = _fixture_rows()
        board = ideas.derive(published, rows, jobs)
        bucket = {"ideas": state if state is not None else {}}
        return ideas.lines_from(board, rows, jobs, actor, bucket, requests=3)

    def test_each_role_reads_its_own_view_of_one_board(self):
        def drain(actor):
            state, found = {}, []
            for _ in range(4):
                role, lines = self.view(actor, state)
                found += lines
            return role, found

        (sol_role, sol), (trim_role, trim) = drain("sol"), drain("actor-jt")
        (tokens_role, tokens), (family_role, family) = drain("actor-jk"), drain("actor-jf")
        self.assertEqual((sol_role, trim_role, tokens_role, family_role), ("sol", "trim", "tokens", "family"))
        self.assertIn("I4 trunk shape: best 60.0, in the best", sol)
        self.assertTrue(any(line.startswith("Closed and not combined: I2") for line in sol))
        self.assertEqual(trim, [])  # its own best is not news to it, and the older bests are in its packet
        self.assertEqual(tokens, ["Your line: n2 250 tok; run best n4 290 tok",
                                  "Structures already covered: I3 another family, I4 trunk shape"])
        self.assertEqual(family, ["I3 another family: attempts 1, best 35.0",
                                  "Structures already covered: I2 fewer branches, I4 trunk shape"])
        self.assertEqual(len({tuple(sol), tuple(trim), tuple(tokens), tuple(family)}), 4)

    def test_trim_hears_another_actors_new_best_not_its_own_and_a_new_trim_skips_old_ones(self):
        published, jobs = _team()
        rows = _fixture_rows()
        rows[1].update(new_best=True, best_ts=25.0)
        board = ideas.derive(published, rows, jobs)
        bucket = {"ideas": {}}
        first = ideas.lines_from(board, rows, jobs, "actor-jt", bucket)[1]
        self.assertEqual([line for line in first if line.startswith("New best")], [])
        later = [*rows[:3], {**rows[3], "job": "job1"}]
        later.append(attempt(5, "job2", ts=50.0, score=70.0, closed=True, verified=True, new_best=True, best_ts=50.0, node="n5"))
        board = ideas.derive(published, later, jobs)
        again = ideas.lines_from(board, later, jobs, "actor-jt", bucket)[1]
        self.assertEqual(len([line for line in again if line.startswith("New best n5 (70.0) from n1")]), 1)
        self.assertEqual(len([line for line in again if line.startswith("New best")]), 1)

    def test_merge_reads_closed_nodes_of_different_ideas_and_their_cheapest_steps(self):
        published, jobs = _team(delegation("jm", "merge", "combine", 5.0))
        rows = _fixture_rows()
        board = ideas.derive(published, rows, jobs)
        costs = lambda proof: [{"step": "s1", "tokens": 5, "heartbeats": 300, "points": 1.0},  # noqa: E731
                               {"step": "s2", "tokens": 9, "heartbeats": 100, "points": 2.0},
                               {"step": "s3", "tokens": 1, "heartbeats": None, "points": 0.0}]
        role, lines = ideas.lines_from(board, rows, jobs, "actor-jm", {}, costs)
        self.assertEqual(role, "merge")
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("I2 fewer branches: best n2, cheapest steps s2 (9 tok, 100 HB), s1 (5 tok, 300 HB)"))
        self.assertTrue(lines[2].startswith("I5 trunk shape: best n1"))

    def test_overflow_lines_arrive_on_the_next_turn_and_only_shown_lines_are_marked_sent(self):
        cap = text.numbers()["idea_push_lines"]
        rows = [attempt(n, idea=f"shape {n}", ts=float(n), score=float(n), closed=True, verified=True) for n in range(1, cap + 4)]
        board = board_of([], rows)
        state: dict = {}
        first = ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1]
        self.assertEqual(len(first), cap)
        self.assertTrue(first[-1].startswith("+"))
        held = set(state["last"]["more"])
        self.assertTrue(held and held.isdisjoint(state["sent"]))
        seen = {line for line in first if not line.startswith("+")}
        second = ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1]
        seen |= {line for line in second if not line.startswith("+")}
        third = ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1]
        seen |= {line for line in third if not line.startswith("+")}
        portfolio = {line for line in seen if " best " in line}
        self.assertEqual(len(portfolio), cap + 3)
        self.assertEqual(ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1], [])

    def test_portfolio_lines_speak_on_change_only(self):
        rows = [attempt(1, idea="shape", ts=1.0, score=40.0, closed=True, verified=True)]
        state: dict = {}
        board = board_of([], rows)
        self.assertTrue(ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1])
        self.assertEqual(ideas.lines_from(board, rows, {}, "sol", {"ideas": state})[1], [])
        rows.append(attempt(2, idea="shape", ts=2.0, score=48.6, closed=True, verified=True))
        again = ideas.lines_from(board_of([], rows), rows, {}, "sol", {"ideas": state})[1]
        self.assertEqual(again, ["I1 shape: best 48.6, promising"])

    def test_sol_hears_an_idea_with_no_attempt_after_the_wait_once(self):
        published, jobs = _team()
        wait = text.numbers()["idea_silent_minutes"] * 60
        board = ideas.derive(published, [], jobs)
        state: dict = {}
        with patch("arena.ideas.time.time", return_value=1.0 + wait - 1):
            quiet = ideas.lines_from(board, [], jobs, "sol", {"ideas": state})[1]
        self.assertFalse(any("no attempt yet" in line for line in quiet))
        with patch("arena.ideas.time.time", return_value=1.0 + wait + 90):
            lines = ideas.lines_from(board, [], jobs, "sol", {"ideas": state})[1]
            again = ideas.lines_from(board, [], jobs, "sol", {"ideas": state})[1]
        self.assertTrue(any(line.endswith("no attempt yet, 5 min") for line in lines + again))
        self.assertFalse(any("no attempt yet" in line for line in again))

    def test_a_refuted_idea_is_told_to_sol(self):
        limit = text.numbers()["idea_refuted_structure_attempts"]
        rows = [attempt(n, idea="dud", ts=float(n), closed=False, verified=False, score=None) for n in range(1, limit + 1)]
        lines = ideas.lines_from(board_of([], rows), rows, {}, "sol", {})[1]
        self.assertTrue(any(f"refuted, {limit} attempts without a gain" in line for line in lines))


class GapTests(unittest.TestCase):
    def test_a_best_with_no_open_structure_besides_the_trunk_is_a_structure_gap(self):
        closed = {"closed": True, "verified": True}
        rows = [attempt(1, idea="trunk", ts=1.0, score=80.0, kept=True, **closed)]
        board = board_of([], rows)
        self.assertEqual(board["trunk"], "I1")
        self.assertEqual(ideas.board_gaps(board, rows), [{"kind": "structure", "ideas": ["I1"]}])
        published = [delegation("ja", "family", "another", 2.0)]
        rows = [attempt(1, idea="trunk", ts=1.0, score=80.0, kept=True, **closed)]
        self.assertEqual(ideas.board_gaps(board_of(published, rows), rows), [])

    def test_two_closed_structures_of_different_owners_are_a_merge_gap_until_a_node_combines_them(self):
        closed = {"closed": True, "verified": True}
        published = [delegation("ja", "family", "another", 1.0)]
        rows = [attempt(1, idea="trunk", ts=2.0, score=80.0, kept=True, proof="p1", **closed),
                attempt(2, "job1", ts=3.0, score=50.0, proof="p2", **closed)]
        self.assertEqual([gap["kind"] for gap in ideas.board_gaps(board_of(published, rows), rows)], ["merge"])
        rows.append(attempt(3, "job1", ts=4.0, score=85.0, proof="p3", **{**closed, "from": ["p1", "p2"]}))
        self.assertEqual(ideas.board_gaps(board_of(published, rows), rows), [])

    def test_the_sol_request_count_when_a_gap_line_was_first_shown_is_kept_and_a_closed_gap_is_forgotten(self):
        closed = {"closed": True, "verified": True}
        rows = [attempt(1, idea="trunk", ts=1.0, score=80.0, kept=True, **closed)]
        board = board_of([], rows)
        bucket: dict = {}
        ideas.lines_from(board, rows, {}, "sol", bucket, requests=7)
        gap = bucket["ideas"]["gaps"]["structure"]
        self.assertEqual(gap["shown"], 7)
        ideas.lines_from(board, rows, {}, "sol", bucket, requests=9)
        self.assertEqual(bucket["ideas"]["gaps"]["structure"]["shown"], 7)
        published = [delegation("ja", "family", "another", 2.0)]
        ideas.lines_from(board_of(published, rows), rows, ideas.job_table(published), "sol", bucket, requests=10)
        self.assertEqual(bucket["ideas"]["gaps"], {})

    def test_sol_requests_count_distinct_usage_rows_of_sol_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.assertEqual(ideas.sol_requests(directory), 0)
            rows = [{"kind": "usage_evidence", "actor_id": "sol", "request_id": "r1"},
                    {"kind": "settle", "actor_id": "sol", "request_id": "r1"},
                    {"kind": "usage_evidence", "actor_id": "sol", "request_id": "r1"},
                    {"kind": "usage_evidence", "actor_id": "sol", "request_id": "r2"},
                    {"kind": "usage_evidence", "actor_id": "worker", "request_id": "r3"}]
            (directory / "cost-ledger.jsonl").write_text("\n".join(json.dumps(item) for item in rows) + "\n")
            self.assertEqual(ideas.sol_requests(directory), 2)


class RunTests(CascadeCase):
    def test_gaps_reports_a_structure_gap_with_the_persisted_shown_request(self):
        rows = [attempt(1, idea="trunk", ts=1.0, score=80.0, kept=True, closed=True, verified=True)]
        snapshot = (rows, {}, board_of([], rows))
        with tempfile.TemporaryDirectory() as temporary, patch.object(ideas, "_snapshot", return_value=snapshot):
            directory = Path(temporary)
            (found,) = ideas.gaps(directory)
            self.assertEqual((found["kind"], found["shown_at_sol_request"]), ("structure", None))
            bucket: dict = {}
            ideas.lines_from(snapshot[2], rows, {}, "sol", bucket, requests=4)
            (directory / reply.DELIVERY_FILE).write_text(json.dumps({"actors": {"sol": bucket}}))
            (found,) = ideas.gaps(directory)
            self.assertEqual(found["shown_at_sol_request"], 4)
            self.assertGreater(found["since_ts"], 0)

    def test_the_tool_gives_the_callers_view_and_looks_up_an_idea(self):
        tools.compile_tool("T", "logic", {"drafts": ["by\n  simp\n  ring"], "idea": "first shape"})
        tools.compile_tool("T", "logic", {"drafts": ["by\n  simp\n  ring\n  exact foo"], "idea": "first shape", "from": "n2"})
        whole = ideas.ideas_tool("logic", {})
        self.assertTrue(whole["ok"])
        found = ideas.ideas_tool("logic", {"idea": "I1"})
        self.assertTrue(found["text"].startswith("I1 first shape (structure, orchestrator): "))
        self.assertIn("Unknown line of work", ideas.ideas_tool("logic", {"idea": "I9"})["text"])
        self.assertFalse(ideas.ideas_tool("logic", {"idea": "I1", "step": "s1"})["ok"])

    def test_a_real_whole_proof_compile_files_one_structure_attempt(self):
        tools.compile_tool("T", "logic", {"drafts": ["by\n  simp\n  ring"], "idea": "shapes"})
        tools.compile_tool("T", "logic", {"drafts": ["by\n  simp\n  ring\n  exact foo", "by\n  simp\n  bad"], "idea": "shapes", "from": "n2"})
        rows, _jobs, board = ideas._snapshot(self.directory)
        idea = board["by_id"]["I1"]
        self.assertEqual((idea["label"], idea["kind"], len(idea["rows"])), ("shapes", "structure", 3))
        self.assertTrue(all(item["idea"] == "I1" for item in rows if not item["harness"]))


if __name__ == "__main__":
    unittest.main()
