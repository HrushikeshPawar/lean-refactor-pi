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


def test_new_shape_signals_fire_on_small_proofs():
    assert "long_simp_list" in signals("theorem t : True := by\n  simp only [a, b, c, d]\n")
    assert "long_simp_list" not in signals("theorem t : True := by\n  simp only [a, b]\n")
    repeated = "theorem t : True := by\n  have := f (a + b + c + d)\n  have := g (a + b + c + d)\n  exact h (a + b + c + d)\n"
    assert "repeated_term" in signals(repeated)
    assert "semicolon_chains" in signals("theorem t : True := by\n  intro x; simp; omega\n")
    assert "semicolon_chains" not in signals("theorem t : True := by\n  intro x <;> simp <;> omega\n")


def test_cost_signals_for_decide_simp_all_and_norm_num_can_fire():
    for closer in ("decide", "simp_all", "norm_num"):
        steps = [("intro x", 10.0), (closer, 90.0)]
        assert f"costly_{closer}" in signals(f"theorem t : True := by\n  intro x\n  {closer}\n", steps)


def test_every_card_signal_is_a_known_signal_and_each_detector_feeds_a_card():
    from arena.proof_signals import SPECIFICITY
    listed = {s for card in patterns.load_cards() for s in card.get("proof_signals", ())}
    assert listed <= set(SPECIFICITY)
    assert {"repeated_rewrite", "long_calc", "costly_decide", "costly_simp_all", "long_simp_list", "repeated_term", "semicolon_chains"} <= listed


def test_grind_options_fires_on_options_and_restricted_lists_only():
    assert "grind_options" in signals("example : True := by\n  grind -ext only [foo]")
    assert "grind_options" in signals("example : True := by\n  grind +splitImp")
    assert "grind_options" not in signals("example : True := by\n  grind")
