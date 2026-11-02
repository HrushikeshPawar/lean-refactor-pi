import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from arena import campaign
from arena import profile as profiler
from arena import tools
from tests.graph_support import FakeRunCase

FIXTURE = Path(__file__).with_name("fixtures") / "trace_profile.txt"


class DiagnoseRefusalTests(FakeRunCase):
    def test_not_closed_puts_the_reason_in_input_and_closed_nodes_in_valid(self):
        open_node = SimpleNamespace(id="n5", status="open")
        projection = SimpleNamespace(nodes=[
            SimpleNamespace(id="n1", status="closed"), SimpleNamespace(id="n3", status="open"),
            SimpleNamespace(id="n2", status="closed"), open_node,
        ])
        with patch.object(tools, "_node", return_value=open_node), patch.object(tools, "_nodes", return_value=([], projection)):
            result = tools.diagnose_tool("T", "logic", {"node": "n5"})
        error = result["error"]
        self.assertEqual(error["code"], "not_closed")
        self.assertEqual(error["input"], "n5 is not a closed proof, so it has no profile")
        self.assertEqual(error["valid"], ["n1", "n2"])

    def test_measure_tokens_answers_without_the_traced_run(self):
        closed = SimpleNamespace(id="n1", status="closed", proof_text="theorem t : True := by\n  simp\n  simp")
        with (
            patch.object(tools, "_node", return_value=closed),
            patch.object(campaign, "diagnose_split", side_effect=AssertionError("must not run")),
        ):
            result = tools.diagnose_tool("T", "logic", {"node": "n1", "measure": "tokens"})
        lines = result["items"][0]["lines"]
        self.assertTrue(any("tok" in line for line in lines), lines)
        self.assertEqual(result["items"][0]["split"], [])


class DiagnoseTests(unittest.TestCase):
    def test_recorded_trace_parses_to_percent_shares(self):
        output = FIXTURE.read_text()
        records, _ = profiler.parse_profile(output, shift=0, start_line=1)
        parts = {(r["file_line"], r["column"], r["depth"]): r.get("split") or {} for r in records}
        profiler.attribute(records)
        steps = [
            {
                "file_line": r["file_line"], "column": r["column"], "depth": r["depth"],
                "proof_line": r["proof_line"], "text": "simp [h]", "self_hb": r["self_hb"],
            }
            for r in records
            if r["kind"] == "tactic" and parts.get((r["file_line"], r["column"], r["depth"]))
        ]
        rows = profiler.split_rows(steps, parts)
        self.assertTrue(rows)
        self.assertGreaterEqual(len(rows[0]["parts"]), 3)
        for row in rows:
            self.assertEqual(row["head"], "simp")
            self.assertTrue(all(isinstance(share, int) and 1 <= share <= 100 for share in row["parts"].values()))
            self.assertLessEqual(abs(sum(row["parts"].values()) - 100), 3)
            self.assertEqual(list(row["parts"].values()), sorted(row["parts"].values(), reverse=True))

    def test_default_profile_run_has_no_trace_options(self):
        self.assertNotIn("trace.profiler", profiler.preamble(4))
        self.assertNotIn("@@", profiler.preamble(4))
        self.assertIn("trace.profiler", profiler.preamble(4, trace=True))

    def test_reply_lines_show_percent_shares_then_the_disclaimer(self):
        from arena import reply

        rows = [{"proof_line": 11, "head": "simp", "hb": 1295, "parts": {"unify": 63, "reduce": 23, "elab": 12, "instance": 2}}]
        lines = reply.split_lines("n3", rows)
        self.assertEqual(lines[1], "L11 simp 1295 HB: unify 63%, reduction 23%, elab 12%, instances 2%")
        self.assertIn("approximate", lines[-1])
        self.assertIn("approximate", reply.split_lines("n3", [])[-1])


class TokenSectionTests(unittest.TestCase):
    def test_token_section_names_costliest_line_repeat_and_empty_line(self):
        from arena import tokview

        line = "  have h : a + b + c + d + e + f + g = g + f + e + d + c + b + a := by omega"
        proof = "theorem t (a b c d e f g : Nat) : a = a := by\n" + "\n".join([line] * 3) + "\n  rfl"
        lines = tokview.token_lines("n1", proof)
        self.assertEqual(lines[0], "n1: where the proof's 101 graded tokens go (exact).")
        self.assertEqual(lines[1], "L2 33 tok: have h : a + b + c + d + e + f + g = g + f + e + d + c + b + a := by omega")
        self.assertEqual(lines[6], "Repeated text (shared once, saves):")
        self.assertEqual(lines[7], "3× 33 tok, saves 29 tok: have h : a + b + c + d + e + f + g = g + f + e + d + c + b + a := by omega")
        self.assertFalse(any("declaration line ends" in row for row in lines))
        lines = tokview.token_lines("n1", proof.replace(":= by\n", ":=\n  by\n", 1))
        self.assertTrue(lines[-1].startswith("The declaration line ends in `:=`"))


class DiagnoseCacheTests(FakeRunCase):
    node = SimpleNamespace(proof_id="p1", proof_text="by simp", heartbeats=100)

    def _split(self, version="v1", **patches):
        with (
            patch.object(campaign, "measure_version", return_value=(version, "a")),
            patch.object(campaign, "profile_in_call"),
            patch.object(campaign, "_cached_profiles", return_value={"p1": {"granularity": "tactic"}}),
            patch.object(profiler, "split_shares", **patches) as traced,
        ):
            try:
                return campaign.diagnose_split("T", "logic", self.node), traced
            except ValueError as error:
                return error, traced

    def test_failed_traced_run_is_cached_and_refuses_without_running_lean(self):
        first, traced = self._split(side_effect=ValueError("Lean timed out while profiling."))
        self.assertEqual(traced.call_count, 1)
        self.assertEqual(str(first), "Lean timed out while profiling.")
        second, traced = self._split(side_effect=AssertionError("must not run"))
        self.assertEqual(traced.call_count, 0)
        self.assertEqual(str(second), "Lean timed out while profiling.")
        errors = [e for e in campaign.events(self.directory) if e.get("kind") == "diagnose" and "error" in e]
        self.assertEqual([e["error"] for e in errors], ["traced_run"])

    def test_heavy_proof_skips_the_traced_run(self):
        self.node = SimpleNamespace(proof_id="p1", proof_text="by simp", heartbeats=50_000)
        got, traced = self._split(side_effect=AssertionError("must not run"))
        self.assertEqual(traced.call_count, 0)
        self.assertIn("too heavy", str(got))
        errors = [e for e in campaign.events(self.directory) if e.get("kind") == "diagnose" and "error" in e]
        self.assertEqual([e["error"] for e in errors], ["too_heavy"])

    def test_cache_key_includes_the_measurement_toolchain(self):
        rows = [{"proof_line": 1, "head": "simp", "hb": 5, "parts": {"unify": 100}}]
        got, traced = self._split("v1", return_value=rows)
        self.assertEqual(got, rows)
        again, traced = self._split("v1", return_value=[])
        self.assertEqual((again, traced.call_count), (rows, 0))
        other, traced = self._split("v2", return_value=[])
        self.assertEqual((other, traced.call_count), ([], 1))
