"""A run's worker model: the OpenRouter GLM entry, the profile flag and its resume check, and the packet's team line."""

import contextlib
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import context, models
from tests.test_text import ROWS, _fixture

run_cli = importlib.import_module("arena.cli.run")
GLM = "glm-5.3-flash"
THEOREM = "Core.InitsUpdatesComm"


class GlmEntryTests(unittest.TestCase):
    def test_glm_entry_validates_and_is_pinned_to_z_ai_on_openrouter(self):
        config = models.validate(models.parse(models.PATH.read_text()))
        self.assertEqual(config["models"][GLM]["provider"], "openrouter-pin")
        self.assertEqual(models.pi_model(GLM, config), "openrouter-pin/z-ai/glm-5.3-flash")
        registered = models.pi_providers(config)["openrouter-pin"]
        self.assertEqual(registered["apiKey"], "$OPENROUTER_API_KEY")
        compat = {row["id"]: row["compat"] for row in registered["models"]}
        self.assertEqual(compat["z-ai/glm-5.3-flash"], {"openRouterRouting": {"only": ["z-ai"]}})
        self.assertEqual(compat["deepseek/deepseek-v4.1-flash-1017"], {"openRouterRouting": {"only": ["deepseek"]}})


class ProfileFlagTests(unittest.TestCase):
    def dry_run(self, profile: str, **flags) -> tuple[int, str]:
        options = run_cli.RunOptions(profile=profile, theorem=THEOREM, run_id="profile-dry-run-test", limit_usd=1.0,
                                     dry_run=True, plain=True, allow_peak=True, **flags)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = run_cli.run(options)
        return code, err.getvalue()

    def test_every_profile_is_accepted_and_an_unknown_one_is_refused(self):
        for profile in models.profile_names():
            with self.subTest(profile=profile):
                self.assertEqual(self.dry_run(profile)[0], 0)
        code, err = self.dry_run("no-such-profile")
        self.assertEqual(code, 2)
        self.assertIn("unknown profile 'no-such-profile'", err)

    def test_resume_refuses_a_different_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "run-config.json").write_text(json.dumps(
                {"theorem": THEOREM, "profile": "openrouter", "model": "gpt-6.1-sol-or",
                 "worker_model": "deepseek-v4.1-flash-or", "limit_usd": 1.0, "thinking": "high", "skill": None}))
            options = run_cli.RunOptions(profile="subscription", theorem=THEOREM, run_id="profile-resume-test",
                                         limit_usd=1.0, resume_run=True, dry_run=True, plain=True, allow_peak=True)
            err = io.StringIO()
            with (patch.object(run_cli, "run_dir", return_value=Path(directory)),
                  contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO())):
                code = run_cli.run(options)
        self.assertEqual(code, 2)
        self.assertIn("resume theorem, profile, or limit differs", err.getvalue())


class WorkerPacketTests(unittest.TestCase):
    def test_packet_names_the_run_worker_model(self):
        cached, measured = _fixture("ski")
        with (
            patch.object(context, "cached_context", return_value=cached),
            patch.object(context, "reference_profile", return_value=measured),
        ):
            body = dict(context.packet_sections(ROWS["ski"], cache_only=True, model="gpt-6.1-sol", worker=GLM))["Team"]
        self.assertIn(f"worker sessions ({GLM})", body)
        self.assertNotIn("deepseek-v4.1-flash", body)


if __name__ == "__main__":
    unittest.main()
