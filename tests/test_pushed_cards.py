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

    def test_a_card_is_never_pushed_twice_to_one_actor_even_on_a_new_best(self):
        directory = Path(tempfile.mkdtemp())
        (directory / "run-config.json").write_text('{"theorem": "T"}')
        with mock.patch("arena.campaign.run_dir", return_value=directory), \
                mock.patch.object(patterns, "step_costs", return_value=[]):
            shown = []
            for node in ("n3", "n4", "n5"):
                with mock.patch("arena.orchestration.run_best", return_value=SimpleNamespace(id=node, proof_text=MIRRORED)):
                    shown.append("".join(patterns.pushed_card("run", "worker-a")))
        titles = [card["title"] for card in patterns.signalled_cards(["same_move_branches"], set())]
        for title in titles:
            self.assertEqual(sum(title in block for block in shown), 1)

    def test_the_new_cards_are_wired_and_carry_short_examples(self):
        cards = {card["id"]: card for card in patterns.load_cards()}
        for card_id in ("S85-state-shared-facts-once", "S86-merge-cases-with-one-inversion", "S87-name-the-lemmas-automation-used"):
            card = cards[card_id]
            self.assertTrue(card["proof_signals"])
            self.assertLessEqual(len(card["before"].splitlines()), 2)
            self.assertLessEqual(len(card["after"].splitlines()), 2)


def test_the_automation_card_is_pushed_for_a_heavy_simp_all():
    ids = [card["id"] for card in patterns.signalled_cards(["costly_simp_all"], set())]
    assert "S87-name-the-lemmas-automation-used" in ids


def test_a_by_simp_witness_fires_its_signal_and_pushes_the_witness_card():
    from arena import proof_signals

    assert "by_simp_witness" in proof_signals.signals("theorem t : True := by\n  exact ⟨0, by simp⟩\n")
    assert "by_simp_witness" not in proof_signals.signals("theorem t : True := by\n  simp\n")
    ids = [card["id"] for card in patterns.signalled_cards(["by_simp_witness"], set())]
    assert "S88-explicit-witness-for-side-goal" in ids
