from types import SimpleNamespace
from unittest.mock import patch

from arena import tools
from tests.graph_support import FakeRunCase


def node(id, tokens, hb, score, verified=True, base=None):
    return SimpleNamespace(
        id=id, proof_id="p" + id, tokens=tokens, heartbeats=hb, score=score, verified=verified,
        edge={"from": ["p" + base]} if base else None,
    )


class TokenHintTests(FakeRunCase):
    def test_merge_hint_names_a_shorter_node_that_lost_on_heartbeats_once(self):
        best, shorter = node("n1", 200, 1000, 70), node("n2", 150, 2500, 60)
        projection = SimpleNamespace(nodes=[best, shorter, node("n3", 195, 3000, 50)])
        with patch.object(tools, "_token_role", return_value=None):
            first = tools._token_hints("logic", [], projection)
            again = tools._token_hints("logic", [], projection)
        self.assertEqual(
            first,
            ["n2 has 150 tokens (−50 vs n1) and 2500 heartbeats (+1500 vs n1), so it scores below n1. "
             "Try combining its structure with the closing steps of n1, which use fewer heartbeats."],
        )
        self.assertEqual(again, [])

    def test_reshape_notice_after_four_small_drafts_once_per_streak(self):
        nodes = [node("n1", 200, 1000, 70)] + [node(f"n{i}", 200 - (i - 1) % 4 - 1, 1000, 60, base="n1") for i in range(2, 7)]
        projection = SimpleNamespace(nodes=nodes)
        sent = []
        with patch.object(tools, "_token_role", return_value="island"):
            for item in nodes[1:]:
                sent.append(tools._token_hints("logic", [{"node": item.id}], projection))
        self.assertEqual([len(facts) for facts in sent], [0, 0, 0, 1, 0])
        self.assertEqual(
            sent[3][0],
            "Your last 4 compiles each changed the token count by under 5. Try a structurally different proof shape: "
            "fewer distinct branch bodies, a shared local helper, or merged symmetric branches. Small edits belong to the trim job.",
        )
