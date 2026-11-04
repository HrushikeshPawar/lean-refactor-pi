"""The run's best is checked on every required toolchain at each spend milestone, and Sol is told of a failure."""

from pathlib import Path
from unittest.mock import patch

from arena import campaign, orchestration, team_reply, text
from tests.graph_support import FakeRunCase


class ToolchainCheckTests(FakeRunCase):
    def test_a_milestone_checks_the_best_on_the_other_pins_once_and_sol_hears_the_failure(self):
        proof = "theorem t := by\n  exact True.intro"
        with patch.object(campaign, "measure_version", return_value=("v1", "a")):
            campaign.record_evaluation("T", "logic", proof, "full", materialize_live=False,
                                       operation={"type": "root", "from": []})
            failed = {"passed": False, "outcome": "proof_error", "error_headlines": ["maximum recursion depth reached"]}
            with patch.object(campaign, "_spend_milestone", return_value=1), \
                    patch.object(campaign, "_toolchain_compile", return_value=failed) as compiled:
                self.assertTrue(campaign._toolchain_check("T", "logic"))
                self.assertFalse(campaign._toolchain_check("T", "logic"))
        self.assertEqual(compiled.call_count, 1)
        event = next(e for e in campaign.events(self.directory) if e.get("kind") == "toolchain_check")
        self.assertEqual((event["milestone"], event["status"], event["versions"]), (1, "fail", {"v2": "fail"}))
        bucket = {}
        kinds, lines = team_reply.notices(self.directory, bucket, None)
        self.assertEqual(kinds[0], "toolchain_fail")
        self.assertTrue(lines[0].startswith("Fix this first:"))
        self.assertIn("toolchain v2 (maximum recursion depth reached)", lines[0])
        self.assertEqual(team_reply.notices(self.directory, bucket, None)[1], [])

    def test_with_all_toolchains_a_new_best_is_checked_before_any_milestone(self):
        proof = "theorem t := by\n  exact True.intro"
        with patch.object(campaign, "measure_version", return_value=("v1", "a")):
            campaign.record_evaluation("T", "logic", proof, "full", materialize_live=False,
                                       operation={"type": "root", "from": []})
            failed = {"passed": False, "outcome": "proof_error", "error_headlines": ["maximum recursion depth reached"]}
            with patch.object(campaign, "_spend_milestone", return_value=0), \
                    patch.object(campaign, "_toolchain_compile", return_value=failed) as compiled:
                self.assertFalse(campaign._toolchain_check("T", "logic"))
                with patch.dict("os.environ", {"ARENA_ALL_TOOLCHAINS": "1"}):
                    self.assertTrue(campaign._toolchain_check("T", "logic"))
                    self.assertFalse(campaign._toolchain_check("T", "logic"))
        self.assertEqual(compiled.call_count, 1)
        self.assertIn("toolchain_fail", team_reply.notices(self.directory, {}, None)[0])


class ToolchainNoticeDetailTests(FakeRunCase):
    def test_the_notice_quotes_the_failing_line_and_error_and_goes_to_helpers_once_with_the_card(self):
        from arena import reply

        proof = "theorem t := by\n  exact True.intro"
        with patch.object(campaign, "measure_version", return_value=("v1", "a")):
            campaign.record_evaluation("T", "logic", proof, "full", materialize_live=False,
                                       operation={"type": "root", "from": []})
            failed = {"passed": False, "outcome": "proof_error",
                      "error_headlines": ["line 9 (proof line 2): invalid pattern(s) for `x.match_3.congr_eq_2`"]}
            with patch.object(campaign, "_spend_milestone", return_value=1), \
                    patch.object(campaign, "_toolchain_compile", return_value=failed):
                campaign._toolchain_check("T", "logic")
        lines = team_reply.notices(self.directory, {}, None)[1]
        self.assertIn("proof line 2: exact True.intro", lines[0])
        self.assertIn("(invalid pattern(s) for `x.match_3.congr_eq_2`)", lines[0])
        self.assertIn("sharing that construct fail the same way", lines[0])
        self.assertTrue(any(line.startswith("Automation options") or "Automation options" in line for line in lines[1:]))
        bucket = {}
        first = reply._toolchain_note("logic", "w1", bucket)
        self.assertEqual(first[0], lines[0])
        self.assertEqual(reply._toolchain_note("logic", "w1", bucket), [])
        self.assertEqual(reply._toolchain_note("logic", "sol", {}), [])


class ToolchainCheckCloseTests(FakeRunCase):
    def test_a_check_closes_the_workspaces_it_opened(self):
        sent = []
        with patch.object(campaign, "workspace", side_effect=lambda row, v, c: Path(f"/w/{v}")), \
                patch.object(campaign.lean_session, "request", side_effect=lambda payload, timeout: sent.append(payload)):
            campaign._close_checked({}, [("v2", "b"), ("v3", "c")])
        self.assertEqual([(p["op"], p["project"]) for p in sent], [("close_project", "/w/v2"), ("close_project", "/w/v3")])


class PortableBestTests(FakeRunCase):
    """A candidate that fails a listed toolchain is never the best; the next-best ones are checked in its place."""

    def setUp(self):
        super().setUp()
        patcher = patch.object(campaign, "measure_version", return_value=("v1", "a"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.ids = {}
        for name, pad in (("a", 0), ("b", 4), ("c", 8), ("d", 12), ("e", 16)):  # a is the shortest, so the highest score
            proof = "theorem t := by\n  exact True.intro" + " " * pad
            self.ids[name] = campaign.record_evaluation(
                "T", "logic", proof, "full", materialize_live=False, operation={"type": "root", "from": []}
            )["proof_id"]

    def check(self, name, failing):
        outcome = ({"passed": False, "outcome": "proof_error", "error_headlines": ["invalid pattern(s)"]}
                   if self.ids[name] in failing else {"passed": True})
        with patch.object(campaign, "_toolchain_compile", return_value=outcome):
            return campaign._toolchain_check("T", "logic", self.ids[name])

    def best(self):
        best = orchestration.run_best(self.directory)
        return best.proof_id if best else None

    def test_a_failing_best_is_not_reported_and_a_runner_up_is_queued_until_one_passes(self):
        self.assertEqual(self.best(), self.ids["a"])
        failing = {self.ids["a"], self.ids["b"]}
        self.assertIsNone(campaign._runner_up(campaign.events(self.directory)))  # nothing failed yet
        self.assertTrue(self.check("a", failing))
        self.assertEqual(self.best(), self.ids["b"])
        rows = {r["id"]: r for r in campaign._summaries(campaign.events(self.directory))}
        self.assertEqual(rows[self.ids["a"]]["toolchain_fail"], {"v2": "invalid pattern(s)"})
        self.assertEqual(campaign.frontier("logic")["best"]["candidate"], f"#{rows[self.ids['b']]['n']}")
        node = orchestration.proof_nodes(self.directory)[self.ids["a"]]
        self.assertEqual((node.verified, node.score, node.versions["v2"]), (False, None, False))
        self.assertEqual(campaign._runner_up(campaign.events(self.directory)), self.ids["b"])
        self.assertTrue(self.check("b", failing))
        self.assertEqual(campaign._runner_up(campaign.events(self.directory)), self.ids["c"])
        self.assertTrue(self.check("c", failing))
        self.assertIsNone(campaign._runner_up(campaign.events(self.directory)))  # c passed: d and e need no check
        self.assertEqual(self.best(), self.ids["c"])

    def test_the_runner_up_window_is_bounded_by_the_numbers_file(self):
        failing = {self.ids[name] for name in "abcd"}
        self.check("a", failing)
        with patch.dict(text.numbers(), {"toolchain_runner_up_checks": 1}):
            self.assertEqual(campaign._runner_up(campaign.events(self.directory)), self.ids["b"])
            self.check("b", failing)
            self.assertEqual(campaign._runner_up(campaign.events(self.directory)), self.ids["c"])  # the window moves down

    def test_the_stop_checks_the_best_and_falls_back_to_the_next_passing_candidate(self):
        failing_proofs = {(self.directory / "proofs" / f"{self.ids[name]}.lean").read_text() for name in "ab"}

        def compile_one(_directory, _row, proof, _version, _commit):
            return ({"passed": False, "outcome": "proof_error", "error_headlines": ["invalid pattern(s)"]}
                    if proof in failing_proofs else {"passed": True})

        with patch.object(campaign, "_toolchain_compile", side_effect=compile_one):
            checked = campaign.final_toolchain_check("T", "logic")
            self.assertEqual(checked, [self.ids["a"], self.ids["b"], self.ids["c"]])
            self.assertEqual(campaign.final_toolchain_check("T", "logic"), [])  # settled: nothing left to check
        self.assertEqual(self.best(), self.ids["c"])

    def test_sol_hears_that_the_higher_candidate_fails_and_which_node_is_the_best(self):
        self.check("a", {self.ids["a"]})
        lines = team_reply.notices(self.directory, {}, None)[1]
        node = orchestration.proof_nodes(self.directory)
        self.assertIn(f"{node[self.ids['a']].id} (", lines[0])
        self.assertIn("toolchain v2 (invalid pattern(s))", lines[0])
        self.assertIn(f"The best that compiles everywhere is {node[self.ids['b']].id}.", lines[0])
