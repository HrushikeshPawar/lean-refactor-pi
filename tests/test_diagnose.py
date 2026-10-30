import unittest
from pathlib import Path

from arena import profile as profiler

FIXTURE = Path(__file__).with_name("fixtures") / "trace_profile.txt"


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
