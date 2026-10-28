import os
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import engine, lean_session


class OneLeanPathTests(unittest.TestCase):
    def test_a_refused_session_reply_is_inconclusive_and_never_compiles_cold(self):
        row = {"name": "T", "file_path": "A.lean"}
        for reply in ({"ok": False, "reason": "stale session: toolchain changed"}, {"ok": False}):
            with (
                patch.dict(os.environ, {lean_session.ENV: "/nonexistent.sock"}),
                patch.object(lean_session, "request", return_value=reply),
                patch.object(engine, "_fingerprint", return_value={"code": "x"}),
                patch.object(engine, "_run_cold") as cold,
                self.assertRaises(engine.LeanInconclusive),
            ):
                engine.run_lean(row, Path("/p"), "text", request_class="full_check")
            cold.assert_not_called()

    def test_request_without_a_session_raises(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(lean_session.ENV, None)
            with self.assertRaises(lean_session.SessionError):
                lean_session.request({"op": "status"}, 1)


if __name__ == "__main__":
    unittest.main()
