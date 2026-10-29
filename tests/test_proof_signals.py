from arena import patterns
from arena.proof_signals import signals

CHAIN = """theorem t (a b c : ℕ) (h1 : a ≤ b) (h2 : b ≤ c) : a ≤ c + 1 := by
  have h3 : a ≤ c := le_trans h1 h2
  have h4 : c ≤ c + 1 := by omega
  have h5 : a ≤ c + 1 := le_trans h3 h4
  exact h5
"""


def test_signals_are_measured_from_the_proof():
    assert signals(CHAIN)[:2] == ["have_chain", "single_use_have"]
    assert signals("theorem t : True := by\n  trivial\n") == []


def test_cost_signal_needs_dominant_closer_step():
    steps = [("intro x", 10.0), ("simp_all", 90.0)]
    assert "costly_closer" in signals("theorem t : True := by\n  intro x\n  simp_all\n", steps)
    assert "costly_closer" not in signals("theorem t : True := by\n  intro x\n  simp_all\n", [("intro x", 50.0), ("simp_all", 50.0)])


def test_signalled_cards_most_specific_first():
    cards = patterns.signalled_cards(["have_rewrite_only", "single_use_have"], set())
    assert cards and all("have_rewrite_only" in card["proof_signals"] for card in cards)
    assert patterns.signalled_cards(["have_rewrite_only"], {card["id"] for card in cards}) == []


def test_wrapper_have_fires_on_an_outer_have_closed_by_exact():
    wrapped = "theorem t (a b : ℕ) (h : a < b) : a ≤ b + 1 := by\n  have h_main : a ≤ b + 1 := by\n    have h1 : a < b := h\n    omega\n  exact h_main\n"
    assert "wrapper_have" in signals(wrapped)
    assert "wrapper_have" not in signals(CHAIN)
