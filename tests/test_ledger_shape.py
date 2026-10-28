from arena import campaign
from tests.graph_support import FakeRunCase


class LedgerShapeTests(FakeRunCase):
    def test_every_event_names_a_proof_as_proof_id(self):
        self.evaluate("theorem t : True := by\n  exact True.intro\n")
        self.evaluate("theorem t : True := by\n  sorry\n")
        history = campaign.events(self.directory)
        named = [event for event in history if event.get("kind") in ("candidate", "evaluation", "current")]
        self.assertTrue(named)
        for event in named:
            self.assertIn("proof_id", event, event)
        self.assertFalse([event for event in history if "candidate_id" in event])
