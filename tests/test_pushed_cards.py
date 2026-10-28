import unittest
from types import SimpleNamespace
from unittest import mock

from arena import patterns

STEP = """cases h with
  | inl hp =>
    cases g with
    | inl hq => exact Or.inl hq
    | inr hp' => exact Or.inr hp
  | inr hq => simp [hq]"""


class PushedCard(unittest.TestCase):
    def test_one_unseen_card_follows_a_new_map_and_is_not_pushed_twice(self):
        import tempfile
        from pathlib import Path

        directory = Path(tempfile.mkdtemp())
        (directory / "run-config.json").write_text('{"theorem": "T"}')
        best = SimpleNamespace(id="n9", proof_text="theorem t : P := by\n  " + STEP.replace("\n", "\n  "))
        with mock.patch("arena.campaign.run_dir", return_value=directory), \
                mock.patch("arena.orchestration.run_best", return_value=best), \
                mock.patch.object(patterns, "costliest_step", return_value=("s2", STEP, "middle")):
            first = patterns.pushed_card("run", "sol")
            second = patterns.pushed_card("run", "sol")
        self.assertEqual(first[0], "Reference card for s2 of best n9; the patterns tool shows more:")
        self.assertNotEqual(first[1], (second or [None, None])[1])

    def test_same_move_branches_bring_the_mirrored_card_first(self):
        import tempfile
        from pathlib import Path

        directory = Path(tempfile.mkdtemp())
        mirrored = """theorem t : P := by
  cases h
  case a ha =>
    cases g with
    | b => exact ⟨_, ha, .mk_b⟩
    | c => obtain ⟨x, rfl⟩ := Foo_bar ha
  case b.a hb ha => exact ⟨_, .mk_b, ha⟩
  case c.a hc => obtain ⟨y, rfl⟩ := Foo_bar hc
"""
        with mock.patch("arena.campaign.run_dir", return_value=directory), \
                mock.patch("arena.orchestration.run_best", return_value=SimpleNamespace(id="n9", proof_text=mirrored)):
            lines = patterns.pushed_card("run", "sol")
        self.assertIn("branches of best n9", lines[0])
        self.assertIn("Give mirrored branches one shared body", lines[1])
