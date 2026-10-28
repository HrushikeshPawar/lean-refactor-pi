import io
import unittest
from unittest.mock import patch

from arena_check.cli import app


class CheckCliTests(unittest.TestCase):
    def test_required_eval_arguments_are_enforced(self):
        with patch("sys.stderr"), self.assertRaises(SystemExit) as result:
            app(["eval"])
        self.assertNotEqual(result.exception.code, 0)

    def test_every_command_has_help(self):
        for name in ("certify", "check", "eval", "smoke"):
            with self.subTest(command=name), patch("sys.stdout", io.StringIO()), patch("sys.stderr", io.StringIO()):
                self.assertIn(app([name, "--help"]), (0, None))
