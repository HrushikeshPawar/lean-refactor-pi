import hashlib
import os
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from arena import campaign, tools
from tests.graph_support import FakeRunCase

ROW = {
    "name": "T",
    "statement": "theorem t : True",
    "src": "theorem t : True := by\n  trivial",
    "version_info": [{"v1": "a"}],
}


RESULT = "## Result"


class ToolCase(FakeRunCase):
    def setUp(self):
        super().setUp()
        for target, value in (
            ("problem", ROW),
            ("_probe_workers", 1),
            ("autocheck", {"checked": []}),
        ):
            item = patch.object(campaign, target, return_value=value)
            item.start()
            self.addCleanup(item.stop)
        pin = patch.object(tools.engine, "run_versions", return_value=[("v1", "a")])
        pin.start()
        self.addCleanup(pin.stop)


class ScratchResultTests(ToolCase):
    def scratch(self, code, output="", measured=None):
        built = {"path": "p", "text": "", "head": 0, "start_line": 1, "end_line": 1, "offset": 0}
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch("arena.scoring.reference", return_value=(1000, 10000)),
            patch.object(tools.engine, "candidate_file", return_value=built),
            patch.object(tools.engine, "run_lean", return_value=None if output is None else (0, output)),
            patch.object(tools, "_history", return_value=[]),
            patch.object(campaign, "run_dir", return_value=self.directory),
        ):
            result = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})
        return (result.get("details") or result)["items"][0]["lines"]

    def test_read_handle_example_is_neutral(self):
        text = (Path(__file__).parents[1] / "agent-text" / "tools" / "read.yaml").read_text()
        self.assertNotIn("ArkLib", text)
        self.assertIn("cslib:Cslib/Foo.lean:120-150", text)

    def test_scratch_refusal_puts_the_reason_in_input_without_valid_values(self):
        result = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "def helper : Nat := 1"})
        error = result["error"]
        self.assertEqual(error["code"], "forbidden")
        self.assertEqual(error["input"], "auxiliary declaration is not allowed in scratch code; remove it")
        self.assertEqual(error["valid"], [])

    def test_scratch_retains_exact_original_code_for_success_failure_and_timeout(self):
        code = "-- original λ context\r\n#check Nat.add_comm\r\n  \r\n"
        shift = tools._SNIPPET_PREFIX.count("\n")
        for output in ("", f"f.lean:{shift + 1}:0: error: fixture failure\n", None):
            with self.subTest(output=output):
                self.scratch(code, output=output)
                saved = [row for row in campaign.events(self.directory) if row["kind"] == "scratch"][-1]
                self.assertEqual(saved["code"], code)
                self.assertEqual(saved["code_sha256"], hashlib.sha256(code.encode()).hexdigest())

    def test_scratch_retains_code_when_context_construction_fails(self):
        code = "#check Nat.add_comm\n"
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", side_effect=RuntimeError("fixture context unavailable")),
        ):
            result = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})
        self.assertFalse(result["ok"])
        self.assertEqual(result["items"][0]["outcome"], "construction_error")
        saved = [row for row in campaign.events(self.directory) if row["kind"] == "scratch"][-1]
        self.assertEqual(saved["code"], code)

    def test_v8_scratch_failure_is_retrievable(self):
        code = "-- original λ\r\n#check Nat.add_comm\r\n"
        lean = patch.object(tools.engine, "run_lean", side_effect=AssertionError("lean must not run"))
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", side_effect=RuntimeError("fixture context unavailable")),
            lean,
        ):
            result = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})
        self.assertFalse(result["ok"])
        self.assertEqual(result["items"][0]["outcome"], "construction_error")
        saved = next(row for row in campaign.events(self.directory) if row.get("experiment_id"))
        with lean:
            found = tools.read_tool("T", "logic", {"experiment": saved["experiment_id"]})
        item = found["items"][0]
        self.assertEqual(item["code"], code)
        self.assertEqual(item["outcome"], "construction_error")
        self.assertIn("fixture context unavailable", "\n".join(item["lines"]))
        self.assertNotEqual(item.get("validity"), "passed")
        legacy = tools.read_tool("T", "logic", {"experiment": "a" * 64})
        campaign._append(self.directory, {"kind": "scratch", "code_sha256": "b" * 64})
        missing = tools.read_tool("T", "logic", {"experiment": "b" * 64})
        self.assertEqual(missing["items"][0]["code_status"], "missing")
        self.assertIsNone(missing["items"][0]["code"])
        self.assertIn("missing code", "\n".join(missing["items"][0]["lines"]))
        self.assertFalse(legacy["ok"])
        built = {"path": "p", "text": "", "head": 0, "offset": 0, "start_line": 1}
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", return_value=built) as build,
            patch.object(tools.engine, "run_lean", return_value=(1, "process failed without a Lean diagnostic")) as run,
        ):
            failed = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat"})["items"][0]
            self.assertEqual(failed["outcome"], "failure")
            short = tools.experiments.short_id("logic", failed["experiment_id"])
            self.assertRegex(short, r"^e\d+$")
            shown = "\n".join(failed["lines"])
            self.assertIn(f"experiment {short};", shown)
            self.assertNotRegex(shown, r"[0-9a-f]{64}")
            readback = tools.read_tool("T", "logic", {"experiment": short})["items"][0]
            self.assertEqual(readback["experiment_id"], failed["experiment_id"])
            self.assertNotRegex("\n".join(readback["lines"]), r"[0-9a-f]{64}")
            repeated = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat"})
            self.assertTrue(any("seen 2 times" in fact for fact in repeated["facts"]))
            with patch.object(tools.engine, "run_lean", side_effect=OSError("transport unavailable")):
                execution = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Bool"})["items"][0]
            self.assertEqual(execution["outcome"], "execution_error")
            with patch.object(tools, "_scratch_messages", side_effect=RuntimeError("renderer unavailable")):
                processing = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Int"})["items"][0]
            self.assertEqual(processing["outcome"], "processing_error")
            self.assertEqual(processing["raw"], "process failed without a Lean diagnostic")
            helper = tools.experiments.accept("logic", "def scratch_helper : Nat := 1", [])
            tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check scratch_helper", "helpers": [helper["experiment_id"]]})
            self.assertIn("def scratch_helper", build.call_args.args[1])
            missing = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat", "helpers": ["missing"]})["items"][0]
            self.assertEqual(missing["outcome"], "dependency_missing")
            self.assertEqual(missing["validity"], "not_a_target_candidate")
            self.assertIn("experiment_id", missing)
            count = run.call_count
            with (
                patch.dict(os.environ, {"ARENA_JOB_ID": "j1", "ARENA_ACTIVATION_ID": "a1"}),
                patch(
                    "arena.orchestration.jobs",
                    return_value={"jobs": [{"activations": [{"activation_id": "a1", "state": "cancelling"}]}]},
                ),
            ):
                cancelled = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Unit"})["items"][0]
            self.assertEqual(cancelled["outcome"], "cancelled")
            self.assertEqual(run.call_count, count)
            with patch.object(tools, "_scratch_cancelled", side_effect=[False, True]):
                during_build = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check String"})["items"][0]
            self.assertEqual(during_build["outcome"], "cancelled")
            self.assertEqual(run.call_count, count)

    def test_result_line_counts_messages_and_body_tokens_only_when_the_snippet_declares(self):
        check = self.scratch("#check Nat.add_comm\n")
        proof = self.scratch("example : 1 = 1 := trivial\n")
        self.assertEqual(check[0], "OK: errors 0, warnings 0")
        self.assertRegex(proof[0], r"^OK: errors 0, warnings 0, body tokens 1 ")
        self.assertFalse([line for line in proof if line.startswith("line 1 tokens")])

    def test_info_outputs_are_a_table_with_their_source_lines_and_warnings_are_deduplicated(self):
        # Lean prints each info command's text after an ARENA_MARK line naming the snippet line.
        shift = tools._SNIPPET_PREFIX.count("\n") + tools._MEASURE_DEFINITION.count("\n")
        output = (
            "ARENA_MARK 2\nNat.add_comm (n m : ℕ) : n + m = m + n\n"
            f"f.lean:{shift + 1}:0: warning: `X` has been deprecated\u0335: use Y\nNote: a long note\n"
            f"f.lean:{shift + 3}:0: warning: `X` has been deprecated\u0335: use Y\n"
        )
        lines = self.scratch("example : True := trivial\n#check Nat.add_comm\nexample : True := trivial\n", output)
        self.assertIn("| 2 | `#check Nat.add_comm` | Nat.add_comm (n m : ℕ) : n + m = m + n |", lines)
        warnings = [line for line in lines if "warning:" in line]
        self.assertEqual(len(warnings), 1)
        self.assertNotIn("Note", "\n".join(lines))
        self.assertNotIn("\u0335", "\n".join(lines))
        self.assertTrue(warnings[0].endswith("(also lines 3)"))
        self.assertFalse([line for line in lines if "line ?" in line])

    def test_v8_scratch_promotes_exact_replacement(self):
        filed = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})
        parent = filed["items"][0]["node"]
        parent_node = next(node for node in tools._nodes("logic")[1].nodes if node.id == parent)
        expected = parent_node.proof_text.replace("sorry", "trivial")
        compiles = len(type(self).calls)
        with patch.object(tools.engine, "run_lean", side_effect=AssertionError("scratch must not compile itself")):
            result = tools.scratch_tool(
                "T", "logic", {"replacement": "trivial", "at": {"node": parent, "steps": [1, 1]}}
            )
        self.assertEqual(len(type(self).calls) - compiles, 1)
        item = result["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["promotion"]["verification"]["cold"], "not_checked")
        child = next(node for node in tools._nodes("logic")[1].nodes if node.id == item["promotion"]["node"])
        self.assertEqual(child.proof_text, expected)
        self.assertEqual(item["promotion"]["derivation"]["from"], [parent_node.proof_id])
        saved = tools.experiments.retrieve("logic", item["experiment_id"])
        self.assertEqual(saved["promotion"]["node"], child.id)
        self.assertEqual(saved["context"]["anchor"]["node"], parent)
        mixed = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat", "replacement": "trivial"})
        self.assertFalse(mixed["ok"])
        self.assertEqual(mixed["error"]["code"], "mixed_form")
        built = {"path": "p", "text": "", "head": 0, "offset": 0, "start_line": 1}
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", return_value=built),
            patch.object(tools.engine, "run_lean", return_value=(0, "")),
        ):
            check = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat"})["items"][0]
            example = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "example : True := trivial"})["items"][0]
            snippet = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "exact ?_"})["items"][0]
        self.assertEqual(check["promotion"]["reason"], "general_check")
        self.assertEqual(example["promotion"]["reason"], "unrelated_example")
        self.assertEqual(snippet["promotion"]["reason"], "ambiguous_snippet")
        helper = tools.experiments.accept("logic", "def scratch_helper : Nat := 1", [])
        refused = tools.scratch_tool(
            "T",
            "logic",
            {"replacement": "trivial", "at": {"node": parent, "steps": [1, 1]}, "helpers": [helper["experiment_id"]]},
        )["items"][0]
        self.assertEqual(refused["promotion"]["reason"], "helper_not_embeddable")
        self.assertEqual(len(type(self).calls) - compiles, 1)
        failed = tools.scratch_tool(
            "T", "logic", {"replacement": "bad", "at": {"node": parent, "steps": [1, 1]}}
        )["items"][0]
        self.assertEqual(failed["promotion"]["state"], "failed")
        self.assertEqual(failed["promotion"]["reason"], "proof_error")
        self.assertTrue(failed["experiment_id"])
        self.assertTrue(failed["promotion"]["node"])


    def test_v8_scratch_promotes_full_theorem_after_repeated_header_lines(self):
        row = {**ROW, "header": "import Mathlib\n\nopen Set Function\n\n"}
        code = "open Set Function\n\ntheorem t : True := by\n  trivial"
        with patch.object(campaign, "problem", return_value=row):
            item = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")


class CascadeToolCase(ToolCase):
    cascade_errors = True

    def sketch(self):
        return tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})["items"][0]["node"]


class ReadGoalSearchTests(CascadeToolCase):
    def test_goal_try_keeps_a_bad_snippet_separate_from_a_good_one(self):
        node = self.sketch()
        with (
            patch(
                "arena.tools.engine.candidate_file",
                return_value={
                    "path": "T.lean",
                    "text": "theorem t : True := by\n  sorry",
                    "head": 0,
                    "start_line": 1,
                },
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["⊢ True"], "rendered": "⊢ True"}),
            patch(
                "arena.tools.engine.lean_try",
                return_value={
                    "results": [{"returncode": 0, "goals_after": None}, {"returncode": 1, "output": "error"}]
                },
            ),
        ):
            result = tools.goal_tool("T", "logic", {"hole": f"{node}.h1", "try": ["trivial", "bad"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["items"]), 3)
        self.assertTrue(result["items"][1]["ok"])
        self.assertFalse(result["items"][2]["ok"])
        # The failure is in the snippet's own verdict line, not repeated as a second error line.
        self.assertIsNone(result["items"][2]["error"])
        self.assertRegex(result["items"][2]["lines"][0], r"^t2 error")
        self.assertEqual(result["items"][1].get("status", "closed"), "closed")

    def test_goal_at_error_line_is_blocked_until_error_is_replaced(self):
        node = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  bad\n  bad"]})["items"][0]["node"]
        with patch(
            "arena.tools._node_result",
            return_value={
                "compat": {"v1": {"diagnostics": [{"severity": "error", "proof_line": 2, "message": "bad"}]}}
            },
        ):
            result = tools.goal_tool("T", "logic", {"node": node, "line": 3})
        self.assertEqual(result["items"][0]["error"]["code"], "goal_blocked")

    def test_goal_try_at_the_failing_line_runs_in_place_of_that_line(self):
        node = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  bad\n  bad"]})["items"][0]["node"]
        failing = {"compat": {"v1": {"diagnostics": [{"severity": "error", "proof_line": 2, "message": "bad"}]}}}
        with (
            patch("arena.tools._node_result", return_value=failing),
            patch(
                "arena.tools.engine.candidate_file",
                return_value={
                    "path": "T.lean",
                    "text": "theorem t : True := by\n  bad\n  bad",
                    "head": 0,
                    "start_line": 1,
                },
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["⊢ True"], "rendered": "⊢ True"}),
            patch(
                "arena.tools.engine.lean_try", return_value={"results": [{"returncode": 0, "goals_after": None}]}
            ) as lean_try,
        ):
            result = tools.goal_tool("T", "logic", {"node": node, "line": 2, "try": ["trivial"]})
        self.assertTrue(result["ok"])
        self.assertEqual(result["items"][1]["ref"], "t1")
        self.assertEqual(lean_try.call_args.args[4]["line"], 1)
        with patch("arena.tools._node_result", return_value=failing):
            blocked = tools.goal_tool("T", "logic", {"node": node, "line": 3})
        error = blocked["items"][0]["error"]
        self.assertEqual(error["code"], "goal_blocked")
        self.assertIn("error at line 2", error["input"])
        self.assertEqual(error["valid"], ["a line up to 2"])

    def test_search_hit_without_a_line_omits_the_line_part(self):
        hits = [
            {"handle": "decl:A.f", "signature": "A.f : Nat", "module": "(this file)", "line": None, "why": "name"},
            {"handle": "decl:A.g", "signature": "A.g : Nat", "module": "Init", "line": 7, "why": "name"},
        ]
        with patch(
            "arena.tools.search.search", return_value={"kind": "name", "queries": [{"query": "A", "hits": hits}]}
        ):
            result = tools.search_tool("T", "logic", {"queries": ["A"]})
        shown = "\n".join(line for item in result["items"] for line in item["lines"])
        self.assertIn("| A.f | Nat | (this file) | name |", shown)
        self.assertIn("| A.g | Nat | Init:7 | name |", shown)
        self.assertNotIn("None", shown)

    def test_goal_try_at_line_targets_the_enclosing_step(self):
        node = self.sketch()
        with (
            patch(
                "arena.tools.engine.candidate_file",
                return_value={
                    "path": "T.lean",
                    "text": "theorem t : True := by\n  sorry",
                    "head": 0,
                    "start_line": 1,
                },
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["⊢ True"], "rendered": "⊢ True"}),
            patch(
                "arena.tools.engine.lean_try",
                return_value={"results": [{"returncode": 0, "goals_after": None}]},
            ) as lean_try,
        ):
            result = tools.goal_tool("T", "logic", {"node": node, "line": 2, "try": ["trivial"]})
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(lean_try.call_args.args[4], {"line": 1, "end_line": 1, "column": 0, "end_column": 7})

    def test_goal_try_inside_a_calc_step_names_the_step_it_replaces(self):
        proof = "theorem t : 1 = 1 := by\n  calc 1 = 1 := by\n      rfl\n    _ = 1 := by\n      rfl"
        node = self.sketch()
        with (
            patch("arena.tools._node", return_value=SimpleNamespace(id="n9", proof_text=proof, proof_id="p", holes=[])),
            patch("arena.tools._primary", return_value={"diagnostics": []}),
            patch("arena.tools._node_result", return_value={}),
            patch(
                "arena.tools.engine.candidate_file",
                return_value={"path": "T.lean", "text": "\n" + proof, "head": 0, "start_line": 2},
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["⊢ 1 = 1"], "rendered": "⊢ 1 = 1"}),
            patch("arena.tools.engine.lean_try", return_value={"results": [{"returncode": 0, "goals_after": None}]}),
        ):
            result = tools.goal_tool("T", "logic", {"node": node, "line": 4, "try": ["rfl"]})
        shown = "\n".join(result["items"][0]["lines"])
        self.assertIn("Line 4 belongs to step s2 (lines 4-5)", shown)
        self.assertIn("replaces that whole step", shown)

    def test_goal_try_inside_an_alternative_replaces_only_that_tactic(self):
        proof = "theorem t : 1 = 1 := by\n  induction 1 with\n  | zero =>\n    simp\n    rfl\n  | succ k ih =>\n    simp"
        tried = {}
        with (
            patch("arena.tools._node", return_value=SimpleNamespace(id="n9", proof_text=proof, proof_id="p", holes=[])),
            patch("arena.tools._primary", return_value={"diagnostics": []}),
            patch("arena.tools._node_result", return_value={}),
            patch("arena.tools.engine.candidate_file", return_value={"path": "T.lean", "text": "\n" + proof, "head": 0, "start_line": 2}),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["g"], "rendered": "g"}),
            patch("arena.tools.engine.lean_try", side_effect=lambda *a: tried.update(hole=a[4]) or {"results": [{"returncode": 0, "goals_after": None}]}),
        ):
            tools.goal_tool("T", "logic", {"node": "n9", "line": 4, "try": ["rfl"]})
        self.assertEqual((tried["hole"]["line"], tried["hole"]["end_line"], tried["hole"]["column"]), (4, 4, 4))

    def test_search_is_per_query_and_does_not_price_hits(self):
        with patch(
            "arena.tools.search.search",
            return_value={
                "kind": "name",
                "queries": [
                    {"query": "", "hits": [], "error": {"code": "empty_query", "input": ""}},
                    {
                        "query": "Nat.add",
                        "hits": [
                            {
                                "handle": "decl:Nat.add_comm",
                                "signature": "Nat.add_comm : _",
                                "module": "Init",
                                "line": 1,
                                "why": "exact",
                            }
                        ],
                    },
                ],
            },
        ):
            result = tools.search_tool("T", "logic", {"queries": ["", "Nat.add"]})
        self.assertTrue(result["ok"])
        self.assertFalse(result["items"][0]["ok"])
        self.assertTrue(result["items"][1]["ok"])
        self.assertNotIn("tokens", result["items"][1])

    def test_search_event_keeps_only_name_handle_module_and_signature_per_hit(self):
        hit = {
            "name": "Nat.add_comm",
            "handle": "decl:Nat.add_comm",
            "signature": "Nat.add_comm : ∀ (n m : ℕ), n + m = m + n",
            "module": "Init.Data.Nat.Basic",
            "line": 7,
            "why": "exact",
            "score": 0.9,
            "tokens": 3,
        }
        miss = {"query": "Nat.zz", "hits": [], "suggestions": ["Nat.zero"]}
        with patch(
            "arena.tools.search.search",
            return_value={"queries": [{"query": "Nat.add", "hits": [hit, {**hit, "name": "Nat.mul_comm"}]}, miss]},
        ):
            tools.search_tool("T", "logic", {"queries": ["Nat.add", "Nat.zz"]})
        events = [event for event in campaign.events(self.directory) if event.get("kind") == "search"]
        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0]["hits"],
            [
                {key: hit[key] for key in ("name", "handle", "module", "signature")},
                {**{key: hit[key] for key in ("handle", "module", "signature")}, "name": "Nat.mul_comm"},
            ],
        )

    def test_search_miss_renders_suggestions(self):
        with patch(
            "arena.tools.search.search",
            return_value={"queries": [{"query": "Nat.ad", "hits": [], "suggestions": ["Nat.add", "Nat.sub"]}]},
        ):
            result = tools.search_tool("T", "logic", {"queries": ["Nat.ad"]})
        self.assertIn("Nat.add, Nat.sub", result["items"][0]["lines"][-1])

    def test_a_missed_name_says_so_lists_nearest_points_to_reading_and_is_shared_between_actors(self):
        near = {"handle": "decl:Nat.add_comm", "name": "Nat.add_comm", "signature": "Nat.add_comm : a + b = b + a",
                "module": "Mathlib.Algebra.Foo", "line": 7, "why": "fuzzy"}

        def asked(query, actor="a"):
            rows = {"queries": [{"query": query, "hits": [near]}]}
            with patch("arena.tools.search.search", return_value=rows) as call, \
                    patch.object(tools.reply, "current_actor", return_value=actor):
                result = tools.search_tool("T", "logic", {"queries": [query]})
            return call.called, "\n".join(result["items"][0]["lines"])

        _, first = asked("Nat.add_commm")
        print(first)
        self.assertIn("Nat.add_commm does not exist in this row's library or imports. Nearest real names, with files:", first)
        self.assertIn("Mathlib/Algebra/Foo.lean:7", first)
        self.assertNotIn("Second miss", first)
        _, second = asked("Nat.add_cmm")
        print(second)
        self.assertIn("Second miss in a row: stop guessing names.", second)
        self.assertIn('"handle": "Mathlib/Algebra/Foo.lean"', second)
        called, shared = asked("Nat.add_commm", actor="b")
        self.assertFalse(called)
        self.assertIn("Nat.add_commm does not exist", shared)

    def test_decl_read_appends_event_and_invalid_hole_view_lists_source(self):
        with (
            patch("arena.tools.search.resolve_handle", return_value={"line": 1}),
            patch.object(
                campaign,
                "source_range",
                return_value={"source": "p", "first": 1, "last": 2, "text": "1: x\n2: y", "next_first": None},
            ),
        ):
            result = tools.read_tool("T", "logic", {"handle": "decl:Nat.add_comm"})
        self.assertTrue(result["ok"])
        self.assertTrue(any(event.get("kind") == "read" for event in campaign.events(self.directory)))
        sketch = self.sketch()
        invalid = tools.read_tool("T", "logic", {"hole": f"{sketch}.h1", "view": "prices"})
        self.assertFalse(invalid["ok"])
        self.assertEqual(invalid["error"]["valid"], ["source"])

    def test_prices_of_an_unmeasured_node_say_n_a_not_none(self):
        node = self.sketch()
        table = {"total": {"tokens": 290, "heartbeats": None, "versions": "0/3"}}
        table["text"] = campaign.render_price_table(table)
        with patch.object(campaign, "price_table", return_value=table):
            result = tools.read_tool("T", "logic", {"node": node, "view": "prices"})
        lines = "\n".join(result["items"][0]["lines"])
        self.assertIn("local heartbeats missing", lines)  # missing is not zero (decision 51)
        self.assertNotIn("None", lines)

    def test_read_map_needs_no_target(self):
        node = self.sketch()
        with patch.object(campaign, "map_view", return_value={"recent": [{"node": node, "status": "open"}]}):
            result = tools.read_tool("T", "logic", {"view": "map"})
            again = tools.read_tool("T", "logic", {"view": "map"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["items"], [])
        map_lines = [line for section in result["context"]["sections"] for line in section]
        self.assertTrue(any(node in line for line in map_lines))
        self.assertEqual([line for section in again["context"]["sections"] for line in section], map_lines)
        missing = tools.read_tool("T", "logic", {"view": "source"})
        self.assertEqual(missing["error"]["code"], "bad_target")


class ToolReplyTextTests(CascadeToolCase):
    def goal_with_tries(self, results: list[dict], request: dict) -> dict:
        with (
            patch(
                "arena.tools.engine.candidate_file",
                return_value={"path": "T.lean", "text": "theorem t : True := by\n  sorry", "head": 0, "start_line": 1},
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": ["⊢ True"], "rendered": "⊢ True"}),
            patch("arena.tools.engine.lean_try", return_value={"results": results}),
        ):
            return tools.goal_tool("T", "logic", request)

    def test_goal_try_reports_each_snippet_verdict_and_tokens_only(self):
        node = self.sketch()
        result = self.goal_with_tries(
            [
                {"returncode": 0, "goals_after": None},
                {"returncode": 0, "goals_after": "case a\n⊢ True\n\ncase b\nh : True\n⊢ True"},
                {"returncode": 1, "output": "T.lean:2:2: error: unknown tactic\n  near x\nT.lean:3:2: error: later"},
                {"timeout": True},
                {"returncode": 1, "goals_after": "⊢ True",
                 "output": "T.lean:2:2: error: unknown identifier 'x'\nT.lean:1:0: error: unsolved goals\n⊢ True"},
            ],
            {"hole": f"{node}.h1", "try": ["trivial", "constructor", "bogus x", "skip", "exact x"]},
        )
        lines = [line for item in result["items"][1:] for line in item["lines"]]
        verdicts = [line for line in lines if line.startswith("t")]
        self.assertEqual(
            [line.split(", tokens")[0] for line in verdicts],
            ["t1 compiles", "t2 open goals 2", "t3 error: unknown tactic near x", "t4 timed out",
             "t5 error: unknown identifier 'x'"],
        )
        self.assertTrue(all(", tokens " in line for line in verdicts))
        # An open snippet shows the goals it leaves, with each case's hypothesis names.
        self.assertIn("case b: h", "\n".join(lines))
        self.assertNotRegex("\n".join(lines), r"delta|n/a|heartbeats|None")

    def test_goal_try_without_line_or_hole_names_both(self):
        node = self.sketch()
        result = tools.goal_tool("T", "logic", {"node": node, "try": ["trivial"]})
        self.assertEqual(result["error"]["code"], "missing_position")
        self.assertIn("line or hole", result["error"]["input"])
        self.assertNotEqual(result["error"]["input"], "None")

    def test_compile_token_check_shows_each_draft_count(self):
        with patch("arena.tools.engine._proof_length", side_effect=lambda proof, _statement=None: len(proof.split())):
            result = tools.compile_tool("T", "logic", {"check": "tokens", "drafts": ["by\n  exact x", "by\n  trivial"]})
        lines = [line for item in result["items"] for line in item["lines"]]
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r"^d1 tokens \d+; n1 has \d+\.$")

    def test_read_of_the_own_theorem_shows_the_reference_node(self):
        with patch("arena.tools.search.resolve_handle", return_value=None) as resolve:
            result = tools.read_tool("T", "logic", {"handle": "decl:T:3-9"})
        resolve.assert_not_called()
        self.assertTrue(result["ok"])
        self.assertEqual(result["items"][0]["ref"], "n1")
        self.assertIn("node n1", result["facts"][0])

    def test_read_of_an_indexed_handle_without_source_is_unknown_with_hints(self):
        missing = ValueError("X.y is not a declaration of the pinned project.")
        with (
            patch("arena.tools.search.resolve_handle", return_value={"line": 1}),
            patch.object(campaign, "source_range", side_effect=missing),
        ):
            result = tools.read_tool("T", "logic", {"handle": "decl:X.y"})
        self.assertEqual(result["error"]["code"], "unknown_handle")
        self.assertTrue(result["error"]["input"].startswith("X.y is not a declaration of the pinned project. A handle is"))
        self.assertTrue(result["error"]["valid"])

    def test_outline_is_a_step_table_and_a_requested_step_shows_its_goals(self):
        node = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  skip\n  trivial"]})["items"][0]["node"]
        bare = tools.read_tool("T", "logic", {"node": node, "view": "outline"})["items"][0]["lines"]
        self.assertEqual(bare[0], RESULT)
        self.assertTrue(bare[1].startswith("| step |"))
        self.assertRegex(bare[2], r"^\| s1 \| 2-2 \| \S+ \| - \| `skip` \|$")  # unmeasured: no heartbeats
        proof_id = campaign.resolve_node_ref(campaign.events(self.directory), node)
        hypotheses = "a : ℕ\nb : ℕ\n"
        goals = [
            {"id": "s1", "before": hypotheses + "⊢ True", "after": hypotheses + "c : ℕ\n⊢ True"},
            {"id": "s2", "before": "⊢ True", "after": None},
        ]
        campaign._append(self.directory, {"kind": "step_goals", "proof_id": proof_id, "goals": goals})
        again = tools.read_tool("T", "logic", {"node": node, "view": "outline"})["items"][0]["lines"]
        self.assertNotIn("⊢ True", "\n".join(again))  # goals only for a requested step
        shown = tools.read_tool("T", "logic", {"node": node, "view": "outline", "step": "s1"})["items"][0]["lines"]
        self.assertEqual(
            shown,
            [
                RESULT,
                "s1 lines 2-2",
                "before: a : ℕ\nb : ℕ\n⊢ True",
                "after: (2 unchanged hypotheses omitted)\nc : ℕ\n⊢ True",
            ],
        )
        missing = tools.read_tool("T", "logic", {"node": node, "view": "outline", "step": "s9"})
        self.assertEqual(missing["error"]["code"], "unknown_step")

    def test_v8_reply_preserves_actionable_evidence(self):
        conclusion = "TargetConclusion"
        binders = " ".join(f"(h{index} : Nat)" for index in range(30))
        signature = f"Nat.long : ∀ {binders}, {conclusion} = {conclusion}"
        hit = {
            "name": "Nat.long",
            "handle": "decl:Nat.long",
            "signature": signature + " `tick",
            "module": "Init",
            "line": 3,
            "why": "exact",
        }
        miss = {
            "query": "Nope.missing",
            "hits": [],
            "error": {"code": "not_found", "input": "Nope.missing", "suggestions": ["List.nil"]},
        }
        with patch("arena.tools.search.search", return_value={"queries": [miss, {"query": "Nat.long", "hits": [hit]}]}):
            found = tools.search_tool("T", "logic", {"queries": ["Nope.missing", "Nat.long"]})
        miss_item, hit_item = found["items"]
        shown = "\n".join(line for item in found["items"] for line in item["lines"])
        self.assertTrue(miss_item["ok"])
        self.assertEqual(miss_item.get("hits"), [])
        self.assertNotIn("invalid", shown.lower())
        self.assertNotIn("List.nil", shown)
        self.assertIn(conclusion, shown)
        self.assertEqual(hit_item["hits"][0]["signature"], signature + " `tick")
        self.assertEqual(shown.count("`") % 2, 0)
        saved = next(event for event in campaign.events(self.directory) if event.get("kind") == "search")
        self.assertEqual(saved["hits"][0]["signature"], signature + " `tick")
        target = "⊢ " + " ".join([conclusion] * 12)
        goals = "\n".join(f"h{index} : Nat" for index in range(40)) + "\n" + target
        node = self.sketch()
        tried = self.goal_with_tries(
            [{"returncode": 1, "output": "T.lean:2:2: error: unsolved goals\n" + goals}],
            {"hole": f"{node}.h1", "try": ["sorry"]},
        )
        body = "\n".join(line for item in tried["items"] for line in item["lines"])
        self.assertIn("open goals", body)
        self.assertNotIn("error:", body)
        self.assertIn(conclusion, body)
        self.assertEqual(tried["items"][1]["goals"], goals)
        pipe_signature = "A|" * 150 + "FINAL_CONCLUSION"
        preview = tools._signature_preview(pipe_signature, 200)
        self.assertIn("FINAL_CONCLUSION", preview)
        self.assertIn("(clipped)", preview)
        self.assertNotIn("|", preview.replace("\\|", ""))
        diagnostic = "unsolved goals\nh : Nat\n⊢ " + "A " * 1600 + "\n  FINAL_CONCLUSION"
        error_preview = tools._error_text(diagnostic, set(), 120)
        self.assertIn("FINAL_CONCLUSION", error_preview)
        self.assertIn("not shown", error_preview)
        case_goals = [
            "case left\nh : " + "Nat " * 100 + "\n⊢ Left\n  LEFT_CONTINUATION",
            "case right\nh : " + "Nat " * 100 + "\n⊢ Right\n  RIGHT_CONTINUATION",
            "h : " + "Nat " * 100 + "\n⊢ Untagged\n  UNTAGGED_CONTINUATION",
        ]
        clipped_cases = tools._preview_keeping_targets(tools._goal_cases(case_goals, 12), 100)
        for identity in ("case left", "case right", "goal 3 of 3 (no case tag)"):
            self.assertIn(identity, clipped_cases)
        for conclusion in ("LEFT_CONTINUATION", "RIGHT_CONTINUATION", "UNTAGGED_CONTINUATION"):
            self.assertIn(conclusion, clipped_cases)
        self.assertNotIn("case left:", clipped_cases)
        self.assertIn("not shown", clipped_cases)
        many_goals = [f"case c{index}\nh : Nat\n⊢ Goal{index}" for index in range(13)]
        raw_goals = "\n\n".join(many_goals)
        trial = self.goal_with_tries(
            [{"returncode": 1, "goals_after": raw_goals, "output": diagnostic}],
            {"hole": f"{node}.h1", "try": ["sorry"]},
        )
        self.assertIn("1 more goals not shown", "\n".join(trial["items"][1]["lines"]))
        self.assertEqual(trial["items"][1]["goals"], raw_goals)
        self.assertEqual(trial["items"][1]["output"], diagnostic)
        with (
            patch(
                "arena.tools.engine.candidate_file",
                return_value={"path": "T.lean", "text": ROW["src"], "head": 0, "start_line": 1},
            ),
            patch("arena.tools.engine.lean_goals", return_value={"goals": many_goals, "rendered": raw_goals}),
        ):
            current = tools.goal_tool("T", "logic", {"hole": f"{node}.h1"})["items"][0]
        self.assertEqual(current["goal"], raw_goals)
        self.assertEqual(current["goals"], many_goals)
        self.assertIn("1 more goals not shown", "\n".join(current["lines"]))


class ReadHandleForgivingTests(CascadeToolCase):
    def test_decl_handle_with_a_literal_first_last_suffix_reads_the_whole_declaration(self):
        with (
            patch("arena.tools.search.resolve_handle", return_value={"line": 1, "end_line": 2}),
            patch.object(
                campaign,
                "source_range",
                return_value={"source": "p", "first": 1, "last": 2, "text": "1: x", "next_first": None},
            ),
        ):
            result = tools.read_tool(
                "T", "logic", {"handle": "decl:Binius.BinaryBasefold.fold_advances_evaluation_poly:first-last"}
            )
        self.assertNotEqual((result.get("error") or {}).get("code"), "bad_handle")
        self.assertTrue(result["ok"])

    def test_file_handle_with_a_source_prefix_reads_the_range_like_the_plain_path(self):
        source = {"source": "p", "first": 1000, "last": 1080, "text": "1000: x", "next_first": None}
        with patch.object(campaign, "source_range", return_value=source) as read:
            result = tools.read_tool(
                "T", "logic", {"handle": "arklib:ArkLib/ProofSystem/Binius/BinaryBasefold/Prelude.lean:1000-1080"}
            )
        self.assertNotEqual((result.get("error") or {}).get("code"), "bad_handle")
        self.assertTrue(result["ok"])
        read.assert_called_once_with("T", "ArkLib/ProofSystem/Binius/BinaryBasefold/Prelude.lean", 1000, 1080)

    def test_node_handle_reads_exactly_like_the_node_parameter(self):
        node = self.sketch()
        self.assertRegex(node, r"^n[1-9][0-9]*$")
        by_handle = tools.read_tool("T", "logic", {"handle": f"node:{node}"})
        by_node = tools.read_tool("T", "logic", {"node": node})
        self.assertNotEqual((by_handle.get("error") or {}).get("code"), "bad_handle")
        self.assertEqual(by_handle, by_node)

    def test_hole_handle_reads_exactly_like_the_hole_parameter(self):
        node = self.sketch()
        by_handle = tools.read_tool("T", "logic", {"handle": f"hole:{node}.h1"})
        by_hole = tools.read_tool("T", "logic", {"hole": f"{node}.h1"})
        self.assertNotEqual((by_handle.get("error") or {}).get("code"), "bad_handle")
        self.assertEqual(by_handle, by_hole)


class ActionableRejectionTests(CascadeToolCase):
    def test_representative_rejections_say_how_to_fix_the_call(self):
        from arena import coordinator

        node = self.sketch()
        step = tools.read_tool("T", "logic", {"node": node, "step": "s1"})["error"]
        self.assertIn("with view outline", " ".join(step["valid"]))
        unknown = tools.read_tool("T", "logic", {"node": "n99"})["error"]
        self.assertIn(node, unknown["valid"])
        hole = tools.read_tool("T", "logic", {"hole": "n99.h1"})["error"]
        self.assertEqual((hole["code"], hole["input"], hole["valid"]), ("invalid_hole", "n99.h1", ["nN.hK"]))
        line = tools.goal_tool("T", "logic", {"node": node, "line": 99})["error"]
        self.assertEqual(line["code"], "invalid_goal")
        self.assertIn("outside the proof", line["input"])
        cancel = coordinator.Coordinator._cancel(object(), {"actor_id": "sol"})
        self.assertEqual((cancel["reason"], cancel["hint"]), ("job_id", "cancel needs job_id, one string."))


class ScratchRealLeanTests(ToolCase):
    """Real `lean` through the real scratch path; the snippet replaces the declaration under a doc comment."""

    SOURCE = "import Lean\n\n/-- doc -/\ntheorem t : True := by\n  trivial\n"

    def run_scratch(self, code):
        import subprocess
        import tempfile
        from pathlib import Path

        if shutil.which("lean") is None:
            self.skipTest("lean is not installed")
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory)
        offset = self.SOURCE.index("theorem t")
        start = self.SOURCE[:offset].count("\n") + 1

        def candidate(row, proof, *args, **kwargs):
            text = self.SOURCE[:offset] + proof.rstrip("\n") + "\n"
            return {"path": directory, "text": text, "head": self.SOURCE.index("/--"), "offset": offset,
                    "start_line": start, "end_line": start + proof.count("\n")}

        def run(row, path, lean_text, **kwargs):
            (directory / "T.lean").write_text(lean_text)
            done = subprocess.run(["lean", "T.lean"], capture_output=True, text=True, cwd=directory)
            return done.returncode, done.stdout + done.stderr

        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch("arena.scoring.reference", return_value=(1000, 10000)),
            patch.object(tools.engine, "candidate_file", side_effect=candidate),
            patch.object(tools.engine, "run_lean", side_effect=run),
            patch.object(tools, "_history", return_value=[]),
            patch.object(campaign, "run_dir", return_value=self.directory),
        ):
            result = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})
        return (result.get("details") or result)["items"][0]["lines"]

    def test_check_under_a_doc_comment_is_not_a_failure(self):
        self.assertEqual(self.run_scratch("#check Nat\n")[0], "OK: errors 0, warnings 0")

    def test_case_tag_hint_lists_the_real_tags(self):
        code = "example (h : p \u2228 q) : True := by\n  cases h\n  case' x.inl => trivial\n"
        result = self.run_scratch(code)
        lines = "\n".join(result)
        self.assertIn("Case tag `x.inl` not found", lines)
        self.assertIn("`inl`: inl", lines)
        self.assertNotIn("x.inlinl", lines)
        self.assertNotIn("\u0335", lines)


class SearchPlaceTests(ToolCase):
    def test_project_hits_show_the_file_handle_read_takes_and_core_hits_the_module(self):
        project = tools._search_row({"name": "B.g", "signature": "Nat", "module": "Physlib.X.Y", "line": 5, "why": "name"})
        core = tools._search_row({"name": "C.h", "signature": "Nat", "module": "Init.Core", "line": 7, "why": "name"})
        self.assertIn("| Physlib/X/Y.lean:5 |", project)
        self.assertIn("| Init.Core:7 |", core)


class LinesAnchorTests(ToolCase):
    def test_lines_select_the_steps_holding_them(self):
        node = SimpleNamespace(id="n4", steps=[
            SimpleNamespace(first_line=2, last_line=3), SimpleNamespace(first_line=4, last_line=9),
            SimpleNamespace(first_line=10, last_line=12),
        ])
        with patch.object(tools, "_node", return_value=node):
            self.assertEqual(tools._lines_as_steps("logic", {"node": "n4", "lines": [5, 11]}), {"node": "n4", "steps": [2, 3]})
            self.assertEqual(tools._lines_as_steps("logic", {"node": "n4", "lines": [1, 3]}), "lines")
            self.assertEqual(tools._lines_as_steps("logic", {"node": "n4", "lines": [5, 6], "steps": [1, 1]}), "anchor")
