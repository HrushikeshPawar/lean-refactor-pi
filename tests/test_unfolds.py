import unittest

from arena import reply, unfolds

# Shape copied from a real v4.33.1 / v4.34.1 run (Buchi `lia` + `grind`, Pauli `decide +kernel`).
PROOF = "theorem t : True := by\n  a\n  b\n  c\n  d"
OUTPUT = """warning: try 'simp' instead of 'simpa'
[grind] Diagnostics
  [thm] E-Matching instances
    [thm] h_yls_a ↦ 5
    [thm] h_yls_e ↦ 5
  [app] Applications
    [app] NatCast.natCast ↦ 9
[diag] Diagnostics
  [reduction] unfolded declarations (max: 84, num: 2):
    [reduction] Set ↦ 84
    [reduction] Language ↦ 26
  [reduction] unfolded reducible declarations (max: 469, num: 2):
    [reduction] outParam ↦ 469
    [reduction] toNA ↦ 66
  [simp] tried theorems (max: 52, num: 1):
      [simp] eq_self ↦ 52 ❌️
  [kernel] unfolded declarations (max: 121824, num: 4):
    [kernel] Decidable.casesOn ↦ 121824
    [kernel] Int.casesOn ↦ 86375
    [kernel] Multiset.Pi.cons ↦ 23040
    [kernel] Fin.cast ↦ 18458
  use `set_option diagnostics.threshold <num>` to control threshold for reporting counters
error-free tail line
"""


class UnfoldsTest(unittest.TestCase):
    def test_parse_reads_every_section_and_merges_reduction_kinds(self):
        counts = unfolds.parse(OUTPUT)
        self.assertEqual(counts["kernel"]["Multiset.Pi.cons"], 23040)
        self.assertEqual(counts["reduction"], {"Set": 84, "Language": 26, "outParam": 469, "toNA": 66})
        self.assertEqual(counts["simp_tried"], {"eq_self": 52})
        self.assertEqual(counts["grind_matches"], {"h_yls_a": 5, "h_yls_e": 5})
        self.assertEqual(counts["grind_apps"], {"NatCast.natCast": 9})

    def test_parse_of_output_without_diagnostics_is_empty(self):
        self.assertEqual(unfolds.parse("error: unsolved goals\n  x : Nat\n"), {})

    def test_shown_collapses_generic_plumbing(self):
        top, plumbing = unfolds.shown(unfolds.parse(OUTPUT)["kernel"], 2)
        self.assertEqual(top, [("Int.casesOn", 86375), ("Multiset.Pi.cons", 23040)])
        self.assertEqual(plumbing, 121824)

    def test_wrap_puts_the_options_on_their_own_line_and_indents_only_the_step(self):
        proof = (
            "theorem t : True := by\n  apply id\n  let c := f\n    (g x)\n  obtain h :\n      a = b := foo\n  simp\n"
            "  · rfl\n    decide"
        )
        steps = [
            {"proof_line": 3, "end_proof_line": 4, "column": 2, "end_column": 9},
            {"proof_line": 5, "end_proof_line": 6, "column": 2, "end_column": 18},
            {"proof_line": 9, "end_proof_line": 9, "column": 4, "end_column": 10},
        ]
        text, placed = unfolds.wrap_steps(proof, steps, "OPT in")
        self.assertEqual(
            text.split("\n"),
            ["theorem t : True := by", "  apply id", "  OPT in", "    let c := f", "      (g x)", "  OPT in",
             "    obtain h :", "        a = b := foo", "  simp", "  · rfl", "    OPT in", "      decide"],
        )
        self.assertEqual([(p["wrapped_line"], p["wrapped_column"]) for p in placed], [(4, 4), (7, 4), (12, 6)])

    def test_wrap_skips_steps_that_do_not_open_their_line(self):
        proof = "theorem t : True := by\n  apply id <;> simp"
        step = {"proof_line": 2, "end_proof_line": 2, "column": 15, "end_column": 19}
        self.assertEqual(unfolds.wrap_steps(proof, [step], "OPT in"), (proof, []))
        self.assertEqual(unfolds.wrappable(proof, [step], 3), [])

    def test_reply_lists_row_specific_names_and_the_change_against_another_node(self):
        after = [{"proof_line": 3, "head": "decide +kernel", "hb": 41750, "counts": unfolds.parse(OUTPUT)}]
        before = [{"proof_line": 3, "head": "decide +kernel", "hb": 52000, "counts": {"kernel": {"Fin.cast": 30000}}}]
        lines = reply.unfold_lines("n4", after, "n2", before)
        joined = "\n".join(lines)
        self.assertIn("Int.casesOn 86375", joined)
        self.assertIn("generic plumbing 121824", joined)
        self.assertNotIn("Decidable.casesOn", joined)
        self.assertIn("Fin.cast: 30000 → 18458", joined)
        self.assertIn("n2", joined)

    def test_chosen_skips_cheap_steps_but_keeps_the_costliest(self):
        entries = [
            {"kind": "tactic", "self_hb": 89830, "share_pct": 99.9, "proof_line": 4, "end_proof_line": 4, "column": 2},
            {"kind": "tactic", "self_hb": 3, "share_pct": 0.0, "proof_line": 3, "end_proof_line": 3, "column": 2},
            {"kind": "term", "self_hb": 50000, "share_pct": 55.0, "proof_line": 2},
        ]
        self.assertEqual([e["proof_line"] for e in unfolds.chosen(entries, PROOF)], [4])
        flat = [{"kind": "tactic", "self_hb": 10, "share_pct": 5.0, "proof_line": n, "end_proof_line": n, "column": 2} for n in (1, 2)]
        self.assertEqual(len(unfolds.chosen(flat, PROOF)), 1)

    def test_hot_steps_descend_into_the_costliest_container_before_the_small_leaves(self):
        proof = "\n".join(["  simp", "  · symm", "    intro g", "    · exact a", "      exact b", "    exact c", "  simp"])

        def entry(line, end, depth, hb, self_hb, column):
            return {"kind": "tactic", "proof_line": line, "end_proof_line": end, "depth": depth, "column": column,
                    "hb": hb, "self_hb": self_hb}

        entries = [entry(1, 1, 0, 700, 700, 2), entry(2, 6, 0, 3000, 3, 2), entry(3, 3, 1, 2, 2, 4),
                   entry(4, 5, 1, 2000, 4, 4), entry(5, 5, 2, 1900, 1900, 6), entry(6, 6, 1, 900, 900, 4),
                   entry(7, 7, 0, 650, 650, 2)]
        # The bullets cannot be wrapped: the split goes to the leaf inside the costliest container, then the cheap leaves.
        self.assertEqual([s["proof_line"] for s in unfolds.hot_steps(entries, proof, 3)], [5, 6, 1])
        flat = [entry(1, 1, 0, 700, 700, 2), entry(7, 7, 0, 650, 650, 2)]
        self.assertEqual([s["proof_line"] for s in unfolds.hot_steps(flat, proof, 3)], [1, 7])

    def test_a_timeout_is_not_saved_so_the_next_call_runs_again(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch

        from arena import campaign

        ledger: list[dict] = []
        node = SimpleNamespace(proof_id="p1", proof_text="theorem t : True := by\n  trivial")
        profile = {
            "p1": {"entries": [{"kind": "tactic", "self_hb": 9, "share_pct": 100, "proof_line": 2, "column": 2}]}
        }
        attempts = []

        def counts(*_args, **_kwargs):
            attempts.append(1)
            if len(attempts) == 1:
                raise unfolds.UnfoldsTimeout("slow")
            return [{"proof_line": 2, "head": "trivial", "hb": 9, "counts": {}}]

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(campaign, "run_dir", return_value=Path(directory)),
            patch.object(campaign, "problem", return_value={}),
            patch.object(campaign, "measure_version", return_value=("v4.34.1", "abc")),
            patch.object(campaign, "profile_in_call"),
            patch.object(campaign, "_cached_profiles", return_value=profile),
            patch.object(campaign, "events", side_effect=lambda _d: list(ledger)),
            patch.object(campaign, "_append", side_effect=lambda _d, event: ledger.append(event)),
            patch.object(unfolds, "step_counts", side_effect=counts),
        ):
            with self.assertRaises(unfolds.UnfoldsTimeout):
                campaign.diagnose_unfolds("row", "run", node)
            self.assertEqual(ledger, [])
            self.assertEqual(campaign.diagnose_unfolds("row", "run", node)[0]["head"], "trivial")
            self.assertEqual(len(attempts), 2)
            campaign.diagnose_unfolds("row", "run", node)
            self.assertEqual(len(attempts), 2)


if __name__ == "__main__":
    unittest.main()
