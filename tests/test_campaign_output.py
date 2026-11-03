"""What the operator sees from `arena campaign`, and the campaign.log it keeps beside the run logs."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rich.console import Console

from arena.cli import campaigns as rc
from tests.test_campaign import LOCK, PLAIN_DRY_RUN, campaign_args, offline_campaign


class Tty(io.StringIO):
    def isatty(self):
        return True


def dry_run(stdout, plain=False):
    with (
        mock.patch.object(
            rc.engine, "problem", side_effect=lambda name: {"name": name, "source": name, "version_info": []}
        ),
        mock.patch("sys.stdout", stdout),
    ):
        return rc.cli_execute(
            rc.CampaignOptions(
                agent_dir=Path("/tmp"),
                prefix="p",
                rows="A.b,C.d",
                profile="openrouter",
                limit_usd=0.1,
                replicates=3,
                cards=False,
                code_mode="off",
                all_toolchains=False,
                dry_run=True,
                show_commands=True,
                plain=plain,
            )
        )


class PlainAndRichPlanTests(unittest.TestCase):
    def test_plain_flag_on_a_terminal_is_todays_lines(self):
        out = Tty()
        self.assertEqual(dry_run(out, plain=True), 0)
        self.assertEqual(out.getvalue(), PLAIN_DRY_RUN)

    def test_a_non_terminal_stdout_is_plain(self):
        out = io.StringIO()
        self.assertEqual(dry_run(out), 0)
        self.assertEqual(out.getvalue(), PLAIN_DRY_RUN)

    def test_a_terminal_shows_the_lane_table(self):
        out = Tty()
        self.assertEqual(dry_run(out), 0)
        text = out.getvalue()
        self.assertIn("default", text)
        self.assertIn("/tmp", text)
        self.assertIn("╭", text)
        self.assertNotEqual(text, PLAIN_DRY_RUN)

    def test_a_dry_run_leaves_no_campaign_log(self):
        out = io.StringIO()
        self.assertEqual(dry_run(out), 0)
        self.assertIn("planned spend $0.60", out.getvalue())
        self.assertFalse((rc.RUNS / "p-campaign" / "campaign.log").exists())


def fake_child(root: Path, codes: dict[str, int]):
    def run(cmd, **_kwargs):
        run_id = cmd[cmd.index("--run-id") + 1]
        (root / run_id).mkdir()
        (root / run_id / "run-config.json").write_text(json.dumps({"packet_sha256": "hash"}))
        return SimpleNamespace(returncode=codes[run_id])

    return run


class CampaignLogTests(unittest.TestCase):
    def test_start_and_done_are_logged_in_plain_mode_and_in_rich_mode(self):
        for rich in (False, True):
            with self.subTest(rich=rich), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                specs = [
                    {**spec, "lane": "default", "agent_dir": "/tmp"}
                    for spec in rc.plan("fake", ["A", "B"], "openrouter", 1)
                ]
                codes = {specs[0]["run_id"]: 0, specs[1]["run_id"]: 75}
                log = rc.CampaignLog(root / "fake-campaign" / "campaign.log")
                out = io.StringIO()
                console = Console(file=io.StringIO(), force_terminal=True, width=100, height=30) if rich else None
                with (
                    offline_campaign(root),
                    mock.patch("time.strftime", return_value="12:00:00"),
                    mock.patch("sys.stdout", out),
                ):
                    rc._run_campaign(
                        campaign_args("fake"),
                        ["A", "B"],
                        ["gpt-6.1-sol-or"],
                        specs,
                        [],
                        LOCK,
                        run_fn=fake_child(root, codes),
                        console=console,
                        log=log,
                    )
                log.close()
                text = log.path.read_text()
                self.assertIn(f"start  {specs[0]['run_id']} (row A, lane default)", text)
                self.assertIn("stop reason none, spend $0.0500", text)
                self.assertIn(f"done   {specs[0]['run_id']} (row A, lane default, exit 0)", text)
                self.assertIn(f"skipped {specs[1]['run_id']}", text)
                self.assertTrue((root / "fake-campaign" / f"{specs[0]['run_id']}.log").is_file())
                if rich:
                    self.assertNotIn("start  ", out.getvalue())
                else:
                    self.assertIn(f"start  {specs[0]['run_id']} (row A, lane default)", out.getvalue())
