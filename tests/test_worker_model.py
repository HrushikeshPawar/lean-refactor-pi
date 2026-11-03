"""A run's worker model: the OpenRouter entries, the profile flag and its resume check, and the packet's team line."""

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
WORKER = "deepseek-v4.1-flash-or"
THEOREM = "Core.InitsUpdatesComm"


class OpenRouterEntryTests(unittest.TestCase):
    def test_each_openrouter_entry_is_pinned_to_its_own_endpoint_without_fallbacks(self):
        config = models.validate(models.parse(models.PATH.read_text()))
        registered = models.pi_providers(config)["openrouter-pin"]
        compat = {row["id"]: row["compat"] for row in registered["models"]}
        self.assertEqual(compat["openai/gpt-6.1-sol"], {"openRouterRouting": {"only": ["openai"], "allow_fallbacks": False}})
        self.assertEqual(
            compat["deepseek/deepseek-v4.1-flash-1017"], {"openRouterRouting": {"only": ["deepseek"], "allow_fallbacks": False}}
        )


class ProfileFlagTests(unittest.TestCase):
    def dry_run(self, profile: str, **flags) -> tuple[int, str]:
        options = run_cli.RunOptions(agent_dir=Path("/tmp"), profile=profile, theorem=THEOREM, run_id="profile-dry-run-test", limit_usd=1.0,
                                     dry_run=True, plain=True, **flags)
        err = io.StringIO()
        # The packet profiles the row in Lean; the flags under test never read it.
        with (patch.object(run_cli, "packet", return_value="packet"),
              contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO())):
            code = run_cli.run(options)
        return code, err.getvalue()

    def test_every_profile_is_accepted_and_an_unknown_one_is_refused(self):
        for profile in models.profile_names():
            with self.subTest(profile=profile):
                self.assertEqual(self.dry_run(profile)[0], 0)
        code, err = self.dry_run("no-such-profile")
        self.assertEqual(code, 2)
        self.assertIn("unknown profile 'no-such-profile'", err)

    def test_resume_under_another_profile_switches_the_models_and_records_it(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory, "run-config.json")
            config.write_text(json.dumps(
                {"run_schema": "v10", "theorem": THEOREM, "profile": "subscription", "model": "gpt-6.1-sol",
                 "worker_model": "deepseek-v4.1-flash", "worker_thinking": "low", "limit_usd": 1.0, "thinking": "high",
                 "skill": None}))
            options = run_cli.RunOptions(agent_dir=Path("/tmp"), profile="deepseek", theorem=THEOREM, run_id="profile-resume-test",
                                         limit_usd=1.0, resume_run=True, plain=True)
            self.assertEqual(run_cli.run_models(options, Path(directory)),
                             [("orchestrator", "deepseek-v4.1-flash"), ("worker", "deepseek-v4.1-flash")])
            run_cli.switch_profile(Path(directory), "subscription", "deepseek", "deepseek-v4.1-flash", "deepseek-v4.1-flash")
            saved = json.loads(config.read_text())
            self.assertEqual((saved["profile"], saved["model"], saved["worker_model"]),
                             ("deepseek", "deepseek-v4.1-flash", "deepseek-v4.1-flash"))
            self.assertEqual([(s["from"], s["to"]) for s in saved["profile_switches"]], [("subscription", "deepseek")])
            # Resumed again under the same profile, the run keeps the models it recorded.
            self.assertEqual(run_cli.run_models(options, Path(directory)),
                             [("orchestrator", "deepseek-v4.1-flash"), ("worker", "deepseek-v4.1-flash")])


class WorkerPacketTests(unittest.TestCase):
    def test_packet_names_the_run_worker_model(self):
        cached, measured = _fixture("ski")
        with (
            patch.object(context, "cached_context", return_value=cached),
            patch.object(context, "reference_profile", return_value=measured),
        ):
            body = dict(context.packet_sections(ROWS["ski"], cache_only=True, model="gpt-6.1-sol", worker=WORKER))["Team"]
        self.assertIn(f"worker sessions ({WORKER})", body)
        self.assertNotIn("worker sessions (deepseek-v4.1-flash)", body)


if __name__ == "__main__":
    unittest.main()
