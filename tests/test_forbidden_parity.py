"""The harness rejects exactly what the vendored Space filter rejects, through one function."""

import unittest

from arena.forbidden import forbidden_label, official_filter

# One sample per rule the Space added on 2026-10-28, plus older ones the harness relied on.
REJECTED = [
    ("IO", "IO.println"),
    ("IO", "(IO Unit)"),
    ("run_tac", "run_tac pure ()"),
    ("by_elab", "by_elab pure ()"),
    ("run_meta", "run_meta pure ()"),
    ("simproc", "simproc foo"),
    ("eval%", "eval% 1"),
    ("unsafe IO", "unsafeBaseIO x"),
    ("decide +native", "decide +native"),
    ("native_decide", "native_decide"),
    ("macro/elab/notation", "macro foo"),
    ("auxiliary declaration", "def foo := 1"),
]


class ForbiddenLabelTests(unittest.TestCase):
    def test_each_construct_is_reported_with_the_official_label(self):
        for label, sample in REJECTED:
            with self.subTest(sample=sample):
                self.assertEqual(forbidden_label(sample), label)
                self.assertEqual(forbidden_label(sample), official_filter()(sample))

    def test_comments_do_not_trigger(self):
        for _label, sample in REJECTED:
            with self.subTest(sample=sample):
                self.assertIsNone(forbidden_label(f"-- {sample}\n"))
                self.assertIsNone(forbidden_label(f"/- {sample} -/\n"))

    def test_heartbeat_names_other_than_max_heartbeats_are_rejected(self):
        self.assertIsNone(forbidden_label("set_option maxHeartbeats 400000 in\n  simp"))
        self.assertIsNone(forbidden_label("set_option synthInstance.maxHeartbeats 40000 in\n  simp"))
        self.assertEqual(forbidden_label("getNumHeartbeats"), "getNumHeartbeats (heartbeat measurement)")
        self.assertEqual(forbidden_label("withHeartbeats x"), "withHeartbeats (heartbeat measurement)")

    def test_allow_sorry_passes_sorry_and_admit_only(self):
        self.assertEqual(forbidden_label("exact sorry"), "sorry")
        self.assertIsNone(forbidden_label("exact sorry", allow_sorry=True))
        self.assertIsNone(forbidden_label("admit", allow_sorry=True))
        self.assertEqual(forbidden_label("exact sorryAx _", allow_sorry=True), "sorryAx")
        self.assertEqual(forbidden_label("sorry <;> native_decide", allow_sorry=True), "native_decide")


if __name__ == "__main__":
    unittest.main()
