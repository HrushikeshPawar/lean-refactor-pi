"""--open-track: the orchestrator's idle-worker notice and the clearer `read` description; both off by default."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from arena import ideas, orchestration, team_reply, text
from arena.cli.run import RunOptions


class IdleNoticeTests(unittest.TestCase):
    def calls(self, directory, delegations, total=8):
        """The notice kinds sol sees on each of its first `total` tool calls."""
        bucket, seen = {}, []
        with patch.object(orchestration, "merge_jobs", return_value=[]), \
                patch.object(orchestration, "token_short", return_value=[]), \
                patch.object(ideas, "lines_for", return_value=("sol", [])), \
                patch.object(orchestration, "_slot_count", return_value=0):
            for call in range(1, total + 1):
                bucket["calls"] = call
                with patch.object(orchestration, "_delegations", return_value=delegations(call)):
                    seen.append(team_reply.notices(directory, bucket, None))
        return seen

    def run_dir(self, name, **config):
        Path(name, "run-config.json").write_text(json.dumps({"theorem": "demo", "workers": 4, **config}))
        return Path(name)

    def test_flag_sends_the_notice_on_call_2_then_every_3rd_until_a_job_exists(self):
        with tempfile.TemporaryDirectory() as name:
            directory = self.run_dir(name, open_track=True)
            seen = self.calls(directory, lambda call: [{"job_id": "j1"}] if call >= 6 else [])
            said = [call for call, (kinds, _) in enumerate(seen, 1) if kinds]
            self.assertEqual(said, [2, 5])
            self.assertEqual(seen[1], (["open_track_idle"], [
                "4 of 4 worker slots are idle. Delegated jobs run in parallel with your own work."]))
            # Without the job the notice would also come on call 8.
            again = self.calls(directory, lambda call: [])
            self.assertEqual([c for c, (kinds, _) in enumerate(again, 1) if kinds], [2, 5, 8])

    def test_no_notice_without_the_flag(self):
        with tempfile.TemporaryDirectory() as name:
            directory = self.run_dir(name)
            self.assertTrue(all(item == ([], []) for item in self.calls(directory, lambda call: [])))

    def test_flag_is_an_off_by_default_run_option(self):
        self.assertFalse(RunOptions(model="m", theorem="t", run_id="r").open_track)


class ReadDescriptionTests(unittest.TestCase):
    def test_the_alternate_text_exists_and_differs_only_as_a_separate_template(self):
        default, alternate = text.render("tools/read.description"), text.render("messages/open-track.read_description")
        self.assertNotEqual(default, alternate)
        for example in ("node:n3", "view:source"):
            self.assertIn(example, alternate)
            self.assertNotIn(example, default)

    def test_the_extension_picks_it_only_under_the_env_flag(self):
        source = Path(orchestration.__file__).parents[1].joinpath("packages/arena-pi/extensions/arena.ts").read_text()
        self.assertIn('process.env.ARENA_OPEN_TRACK === "1" ? "messages/open-track.read_description" : "tools/read.description"',
                      source)
        self.assertEqual(source.count("tools/read.description"), 1)


class HarnessStartTests(unittest.TestCase):
    def test_harness_starts_island_jobs_once_after_the_delay_and_only_with_the_flag(self):
        started = []

        def fake_delegate(directory, **kwargs):
            started.append(kwargs)
            return {"operation_id": kwargs["operation_id"]}

        def run(config, age):
            with tempfile.TemporaryDirectory() as name:
                Path(name, "run-config.json").write_text(json.dumps({"theorem": "demo", "workers": 4, **config}))
                firsts = {f"j{i}": {"creator": "harness", "operation_id": item["operation_id"]}
                          for i, item in enumerate(started)}
                with patch.object(orchestration, "events", return_value=[{"ts": time.time() - age}]), \
                        patch.object(orchestration, "_run_status", return_value="running"), \
                        patch.object(orchestration, "_slot_open", return_value=True), \
                        patch.object(orchestration, "_delegations", return_value=list(firsts.values())), \
                        patch.object(orchestration, "_first_delegations", return_value=firsts), \
                        patch.object(orchestration, "run_best", return_value=None), \
                        patch.object(orchestration, "delegate", fake_delegate):
                    return orchestration.start_open_track(Path(name), None)

        self.assertEqual(run({}, 1000), [])
        self.assertEqual(run({"open_track": True}, 10), [])
        self.assertEqual(len(run({"open_track": True}, 1000)), 2)
        self.assertEqual([item["objective"] for item in started], ["tokens", "heartbeats"])
        self.assertTrue(all(item["creator"] == "harness" for item in started))
        self.assertEqual(run({"open_track": True}, 1000), [])
        self.assertEqual(len(started), 2)
