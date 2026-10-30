"""--code-mode: the `run` tool for workers and Sol; off by default, with no text or environment change when off."""

import json
import tempfile
import unittest
from pathlib import Path

from arena import pi_rpc, text
from arena.cli.run import RunOptions, run
from arena.run_dir import RUN_SCHEMA


class CodeModeOptionTests(unittest.TestCase):
    def test_option_is_off_by_default_and_unknown_values_are_refused(self):
        self.assertEqual(RunOptions(agent_dir=Path("/tmp"), profile="openrouter", theorem="t", run_id="r").code_mode, "off")
        options = RunOptions(agent_dir=Path("/tmp"), profile="openrouter", theorem="Core.InitsUpdatesComm", run_id="code-mode-bad",
                             code_mode="everyone", dry_run=True, plain=True)
        self.assertEqual(run(options), 2)

    def test_run_writes_the_value_only_when_on_and_resume_reads_it_back(self):
        source = Path(pi_rpc.__file__).parents[1].joinpath("arena/cli/run.py").read_text()
        self.assertIn('**({"code_mode": args.code_mode} if args.code_mode != "off" else {}),', source)
        self.assertIn("args.code_mode = config.code_mode", source)
        self.assertIn('if args.code_mode in ("sol", "all"):\n        env["ARENA_CODE_MODE"] = "1"', source)

    def test_recorded_packet_hash_covers_the_packet_alone_not_cards_or_code_mode_text(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        import importlib

        run_cli = importlib.import_module("arena.cli.run")

        args = SimpleNamespace(preflight=False, theorem="t", model="m", worker_model="w", cards=True, code_mode="sol")
        with patch.object(run_cli, "packet", return_value="PACKET"):
            prompt, certified = run_cli.run_prompt(args)
        self.assertEqual(certified, "PACKET")
        self.assertTrue(prompt.startswith("PACKET") and len(prompt) > len("PACKET"))


class WorkerLaunchTests(unittest.TestCase):
    def launch(self, **config):
        with tempfile.TemporaryDirectory() as name:
            Path(name, "run-config.json").write_text(json.dumps({"run_schema": RUN_SCHEMA, "theorem": "demo", **config}))
            return pi_rpc.worker_launch(Path(name), run_id="r", worker_actor_id="w", worker_session_id="s",
                                        job_id="j", activation_id="a", anchor={"node": "n1"},
                                        model="deepseek-v4.1-flash")

    def test_off_leaves_the_worker_tools_and_env_unchanged(self):
        for config in ({}, {"code_mode": "off"}, {"code_mode": "sol"}):
            with self.subTest(config=config):
                launch = self.launch(**config)
                self.assertEqual(launch["tools"], list(pi_rpc.WORKER_TOOLS))
                self.assertNotIn("ARENA_CODE_MODE", launch["env"])

    def test_workers_and_all_add_the_run_tool_and_env(self):
        for mode in ("workers", "all"):
            with self.subTest(mode=mode):
                launch = self.launch(code_mode=mode)
                self.assertEqual(launch["tools"], [*pi_rpc.WORKER_TOOLS, "run"])
                self.assertEqual(launch["argv"][launch["argv"].index("--tools") + 1], ",".join(launch["tools"]))
                self.assertEqual(launch["env"]["ARENA_CODE_MODE"], "1")


class CodeModeTextTests(unittest.TestCase):
    def test_run_description_and_messages_render_with_every_placeholder_filled(self):
        rendered = [text.render("tools/run.description"), text.render("tools/run.params.code")]
        rendered += [
            text.render("messages/code-mode.call_cap"),
            text.render("messages/code-mode.timeout"),
            text.render("messages/code-mode.script_error", message="x is not defined"),
            text.render("messages/code-mode.output_cut"),
            text.render("messages/code-mode.calls", count=2, tools="compile, goal"),
        ]
        for line in rendered:
            with self.subTest(line=line[:40]):
                self.assertNotIn("{", line)
                self.assertNotIn("}", line)
        self.assertIn(str(text.numbers()["code_mode_max_calls"]), rendered[2])


class CodeModeGuidanceTests(unittest.TestCase):
    def test_sol_guidance_says_whether_workers_have_the_tool(self):
        from arena.cli.run import code_mode_packet

        ideas = text.render("packet/code-mode.ideas")
        self.assertIn(ideas, code_mode_packet("sol"))
        self.assertIn(text.render("packet/code-mode.sol"), code_mode_packet("sol"))
        self.assertIn(text.render("packet/code-mode.sol_and_workers"), code_mode_packet("all"))

    def test_worker_packet_has_the_guidance_only_with_the_flag(self):
        from arena import context

        source = Path(context.__file__).read_text()
        self.assertIn('if code_mode else []', source)
        directory = Path(tempfile.mkdtemp())
        (directory / "run-config.json").write_text(json.dumps({"run_schema": RUN_SCHEMA, "theorem": "demo", "code_mode": "all"}))
        from arena import orchestration

        self.assertTrue(orchestration.workers_code_mode(directory))
        (directory / "run-config.json").write_text(json.dumps({"run_schema": RUN_SCHEMA, "theorem": "demo", "code_mode": "sol"}))
        self.assertFalse(orchestration.workers_code_mode(directory))


if __name__ == "__main__":
    unittest.main()
