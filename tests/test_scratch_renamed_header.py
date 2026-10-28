"""Scratch promotes a header that states the target type under any theorem or lemma name."""

import unittest
from unittest.mock import patch

from arena import campaign, tools
from tests.test_tools_read_goal_search import ROW, ToolCase


class RenamedHeaderTests(ToolCase):
    def test_a_renamed_header_with_the_target_type_is_promoted_as_the_target(self):
        code = "lemma foo : True := by\n  trivial"
        item = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["context"]["form"], "full_target")
        self.assertEqual(item["code"], "theorem t : True := by\n  trivial")

    def test_a_renamed_header_is_found_after_the_target_preamble(self):
        row = {**ROW, "header": "import Mathlib\n\nopen Set Function\n\n"}
        code = "open Set Function\n\nlemma foo : True := by\n  trivial"
        with patch.object(campaign, "problem", return_value=row):
            item = tools.scratch_tool("T", "logic", {"from": ["new"], "code": code})["items"][0]
        self.assertEqual(item["promotion"]["state"], "promoted")
        self.assertEqual(item["code"], "open Set Function\n\ntheorem t : True := by\n  trivial")

    def test_a_different_type_stays_unpromoted(self):
        with (
            patch.object(tools.engine, "versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "run_versions", return_value=[("v", "c")]),
            patch.object(tools.engine, "candidate_file", return_value={"path": "p", "text": "", "head": 0, "offset": 0, "start_line": 1}),
            patch.object(tools.engine, "run_lean", return_value=(0, "")),
        ):
            item = tools.scratch_tool("T", "logic", {"from": ["new"], "code": "lemma foo : False := by\n  trivial"})["items"][0]
        self.assertEqual(item["promotion"]["reason"], "ambiguous_snippet")


class RenameTargetHeaderTests(unittest.TestCase):
    def test_binders_on_one_line(self):
        code = "theorem zzz (x : Nat) : x + 0 = x := by simp"
        self.assertEqual(
            tools._rename_target_header(code, 0, "theorem foo (x : Nat) : x + 0 = x"),
            "theorem foo (x : Nat) : x + 0 = x := by simp",
        )

    def test_binders_reflowed_over_two_lines(self):
        code = "lemma zzz (x : Nat)\n    (y : Nat) : x + y = y + x := by\n  omega"
        self.assertEqual(
            tools._rename_target_header(code, 0, "theorem foo (x : Nat) (y : Nat) :\n    x + y = y + x"),
            "theorem foo (x : Nat) (y : Nat) :\n    x + y = y + x := by\n  omega",
        )

    def test_implicit_and_instance_binders(self):
        statement = "theorem foo {α : Type*} [inst : Foo α] (a : α) : bar a = a"
        code = "theorem zzz {α : Type*} [inst : Foo α]\n    (a : α) : bar a = a := by\n  simp"
        self.assertEqual(
            tools._rename_target_header(code, 0, statement),
            statement + " := by\n  simp",
        )

    def test_benchmark_header_with_measure_binders(self):
        statement = (
            "lemma fundamental_theorem_of_variational_calculus' {f : Y → V}\n"
            "    (μ : Measure Y) [IsFiniteMeasureOnCompacts μ] [μ.IsOpenPosMeasure]\n"
            "    [OpensMeasurableSpace Y]\n"
            "    (hf : Continuous f) (hg : ∀ g, IsTestFunction g → ∫ x, ⟪f x, g x⟫_ℝ ∂μ = 0) :\n"
            "    f = 0"
        )
        code = (
            "lemma zzz {f : Y → V} (μ : Measure Y) [IsFiniteMeasureOnCompacts μ] [μ.IsOpenPosMeasure]\n"
            "    [OpensMeasurableSpace Y] (hf : Continuous f)\n"
            "    (hg : ∀ g, IsTestFunction g → ∫ x, ⟪f x, g x⟫_ℝ ∂μ = 0) : f = 0 := by\n  sorry"
        )
        self.assertEqual(tools._rename_target_header(code, 0, statement), statement + " := by\n  sorry")

    def test_mismatched_binder_stays_unpromoted(self):
        code = "theorem zzz (x : Int) : x + 0 = x := by simp"
        self.assertIsNone(tools._rename_target_header(code, 0, "theorem foo (x : Nat) : x + 0 = x"))


if __name__ == "__main__":
    unittest.main()
