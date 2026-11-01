"""The reference node starts as the run best, from the kickoff measurement; no Lean."""

import json
import tempfile
import unittest
from pathlib import Path

from arena import campaign, tools

THEOREM = "Cslib.LambdaCalculus.LocallyNameless.Fsub.Typing.preservation"


def _passed(tokens, heartbeats, proxy):
    return {"compat": {"v": {"passed": True}}, "tokens": tokens, "heartbeat": heartbeats,
            "metrics": {"proxy": proxy}}


class ReferenceStartsBestTests(unittest.TestCase):
    def test_regressed_candidate_is_not_best_and_is_not_submitted(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            versions = [["v", "pin"]]
            rows = [{"kind": "init", "theorem": THEOREM, "versions": versions},
                    {"kind": "candidate", "proof_id": "ref", "origin": "reference", "parents": []}]
            (directory / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            campaign._record_reference_measurement(directory, THEOREM, "ref", [("v", "pin")])
            with (directory / "ledger.jsonl").open("a") as handle:
                for row in (
                    {"kind": "candidate", "proof_id": "bad", "origin": "model", "parents": ["ref"]},
                    {"kind": "evaluation", "proof_id": "bad", "mode": "full", "result": _passed(398, 69132, 5.59)},
                ):
                    handle.write(json.dumps(row) + "\n")
            history = campaign.events(directory)
            by_id = {row["id"]: row for row in campaign._summaries(history)}
            self.assertEqual((by_id["ref"]["score"], by_id["ref"]["verified"]), (33.33, True))
            self.assertIsNone(tools._best_label(history, "bad"))
            self.assertIsNotNone(tools._best_label(history, "ref"))
