import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from arena import result


class ResultTests(unittest.TestCase):
    def build(self, directory: Path, stop_reason=None, state_reason=None):
        config = mock.Mock(run_schema="v10", theorem="T")
        state = {"total": 0.25, "stop_reason": state_reason}
        with (
            mock.patch.object(result, "open_run", return_value=config),
            mock.patch.object(result, "read_state", return_value=state),
            mock.patch.object(result, "run_threshold", return_value=2.5),
        ):
            return result.write_result(directory, stop_reason)

    def test_runner_stop_reason_wins_and_best_comes_from_the_submission(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "submission.json").write_text(
                json.dumps({"candidate": "#2", "proof_id": "p2", "proxy": 71.5, "tokens": 50, "heartbeats": 9})
            )
            (directory / "submission.lean").write_text("x")
            written = self.build(directory, "lean_unhealthy", "limit_reached")
            self.assertEqual(json.loads((directory / "result.json").read_text()), written)
            self.assertEqual(written["stop_reason"], "lean_unhealthy")
            self.assertEqual(written["best"]["score"], 71.5)
            self.assertEqual(written["submission"], str(directory / "submission.lean"))
            self.assertIn("Spent $0.250000 of the $2.50 limit", result.render_lines(written))

    def test_no_submission_leaves_best_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            written = self.build(Path(tmp))
            self.assertEqual((written["best"], written["submission"], written["stop_reason"]), (None, None, "model_stopped"))
