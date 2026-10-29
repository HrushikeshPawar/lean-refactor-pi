import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from arena import patterns

PLAIN = "theorem t : P := by\n  exact h"
MIRRORED = """theorem t : P := by
  cases h
  case a ha =>
    cases g with
    | b => exact ⟨_, ha, .mk_b⟩
    | c => obtain ⟨x, rfl⟩ := Foo_bar ha
    | d => exact Or.inl ha
    | e => simp [ha]
  case b.a hb ha => exact ⟨_, .mk_b, ha⟩
  case c.a hc => obtain ⟨y, rfl⟩ := Foo_bar hc
  case d.a hd => exact Or.inl hd
  case e.a he => simp [he]
"""


class PushedCard(unittest.TestCase):
    def push(self, proof: str, times: int = 1) -> list[list[str]]:
        directory = Path(tempfile.mkdtemp())
        (directory / "run-config.json").write_text('{"theorem": "T"}')
        with mock.patch("arena.campaign.run_dir", return_value=directory), \
                mock.patch.object(patterns, "step_costs", return_value=[]), \
                mock.patch("arena.orchestration.run_best", return_value=SimpleNamespace(id="n9", proof_text=proof)):
            return [patterns.pushed_card("run", "sol") for _ in range(times)]

    def test_a_proof_without_a_signalled_shape_gets_no_push(self):
        self.assertEqual(self.push(PLAIN), [[]])

    def test_same_move_branches_bring_the_mirrored_card_once(self):
        first, second = self.push(MIRRORED, 2)
        self.assertEqual(first[0], "Reference card that fits the shape of best n9; the patterns tool shows more:")
        self.assertIn("Give mirrored branches one shared body", first[1])
        self.assertNotIn("Give mirrored branches one shared body", "".join(second))
