"""FakeRun follows the one Lean path unless a test opts out."""

from tests.pi_support import FakeRun


def test_fakerun_uses_the_lean_session_unless_a_test_opts_out():
    cold = FakeRun([{"text": "done"}], session=False)
    warm = FakeRun([{"text": "done"}])
    try:
        assert "--no-lean-session" in cold.command
        assert "--no-lean-session" not in warm.command
    finally:
        cold.cleanup()
        warm.cleanup()
