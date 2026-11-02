"""Live progress view: state from Pi events, figures from a fixture run directory, rendering, plain fallback."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rich.console import Console

from arena.cli import live


def assistant(output=10, cache_read=0, cache_write=0, input_tokens=5, error=None, stop="toolUse"):
    usage = {"input": input_tokens, "output": output, "cacheRead": cache_read, "cacheWrite": cache_write}
    usage["totalTokens"] = sum(usage.values())
    message = {"role": "assistant", "stopReason": stop, "usage": usage}
    if error:
        message["errorMessage"] = error
    return {"type": "message_end", "message": message}


EVENTS = [
    {"type": "message_end", "message": {"role": "user"}},
    {
        "type": "tool_execution_start",
        "toolName": "compile",
        "toolCallId": "c1",
        "args": {"drafts": ["a"], "base": "n1"},
    },
    assistant(output=100, cache_read=900, cache_write=50, input_tokens=50),
    {"type": "tool_execution_end", "toolName": "compile", "toolCallId": "c1", "result": {"content": [{"text": "ok"}]}},
    {"type": "auto_retry_start", "attempt": 1, "maxAttempts": 3, "errorMessage": "overloaded"},
    {"type": "compaction_start"},
    assistant(output=20, cache_read=100, cache_write=0, input_tokens=0, stop="stop"),
    {"type": "tool_execution_end", "toolName": "search", "toolCallId": "s1"},
    {"type": "agent_settled"},
]


def result(proxy, tokens, heartbeats, passed=True):
    return {
        "compat": {"v1": {"passed": passed}},
        "metrics": {"proxy": proxy},
        "tokens": tokens,
        "heartbeat": heartbeats,
    }


def write_run(directory: Path) -> None:
    """Reference n1 (score 10), n2 from n1 verified at 42.5, n3 from n2 broken."""
    (directory / "proofs").mkdir(parents=True)
    (directory / "run-config.json").write_text(
        json.dumps({"theorem": "Fixture.thm", "model": "fixture-model", "limit_usd": 0.5})
    )
    (directory / "cost-ledger.jsonl").write_text(
        "\n".join(
            json.dumps(row)
            for row in (
                {"kind": "reserve", "usd": 0.3},
                {"kind": "settle", "usd": 0.1, "usage_known": True},
                {"kind": "settle", "usd": 0.025, "usage_known": True},
                {"kind": "settle", "usd": 9.0, "usage_known": False},
                {"kind": "control", "stop": None},
            )
        )
        + "\n"
    )
    ledger = [
        {"kind": "init", "theorem": "Fixture.thm", "versions": ["v1"], "ts": 1},
        {"kind": "candidate", "proof_id": "ref", "origin": "reference"},
        {"kind": "evaluation", "proof_id": "ref", "mode": "full", "result": result(10.0, 900, 5000)},
        {"kind": "candidate", "proof_id": "aaa", "origin": "model"},
        {"kind": "edge", "proof_id": "aaa", "from": ["ref"], "type": "edited_from"},
        {"kind": "evaluation", "proof_id": "aaa", "mode": "full", "result": result(42.5, 410, 1234)},
        {"kind": "candidate", "proof_id": "bbb", "origin": "model"},
        {"kind": "edge", "proof_id": "bbb", "from": ["aaa"], "type": "edited_from"},
        {"kind": "evaluation", "proof_id": "bbb", "mode": "fast", "result": result(None, 300, 900, passed=False)},
    ]
    (directory / "ledger.jsonl").write_text("\n".join(json.dumps(row) for row in ledger) + "\n")
    for ident in ("ref", "aaa", "bbb"):
        (directory / "proofs" / f"{ident}.lean").write_text("theorem t : True := by\n  trivial\n")


class EventStateTests(unittest.TestCase):
    def test_counters_follow_the_event_sequence(self):
        view = live.RunView("r1", Path("/nonexistent"))
        for event in EVENTS:
            view.on_event(event)
        self.assertEqual((view.requests, view.tool_calls, view.retries, view.compactions), (2, 2, 1, 1))
        self.assertEqual((view.tokens_in, view.tokens_out, view.cache_read), (1100, 120, 1000))

    def test_recent_events_keep_only_the_newest(self):
        view = live.RunView("r1", Path("/nonexistent"))
        for index in range(live.RECENT_EVENTS + 5):
            view.add_line(f"line {index}")
        self.assertEqual(len(view.lines), live.RECENT_EVENTS)
        self.assertEqual(view.lines[-1], f"line {live.RECENT_EVENTS + 4}")


class RunDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.directory = Path(self.tmp.name) / "run"
        write_run(self.directory)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_live_control_total_wins_over_an_older_result(self):
        (self.directory / "result.json").write_text(json.dumps({"spent_usd": 0.01, "limit_usd": 9}) + "\n")
        (self.directory / "control.jsonl").write_text("{}\n")
        with mock.patch("arena.run_control.observed_spend", return_value={"total": 0.4, "limit_usd": 0.5}):
            figures = live.RunDirPoller(self.directory).poll()
        self.assertAlmostEqual(figures.spent_usd, 0.4)
        self.assertAlmostEqual(figures.limit_usd, 0.5)

    def test_a_running_run_with_a_run_stop_row_shows_stopping(self):
        view = live.CampaignView("pfx", [{"run_id": "run"}], self.directory.parent, 0.5)
        view.run_started({"run_id": "run"})
        run = view.runs[0]
        run.figures = live.RunDirPoller(self.directory).poll()
        self.assertEqual(view._status(run).plain, "running")
        with mock.patch("arena.run_control.stopped", return_value=True):
            run.figures = live.RunDirPoller(self.directory).poll()
            (self.directory / "control.jsonl").write_text("{}\n")
            run.figures = live.RunDirPoller(self.directory).poll()
        self.assertEqual(view._status(run).plain, "stopping")

    def test_result_json_spend_is_used_when_the_run_has_no_control_ledger(self):
        (self.directory / "result.json").write_text(json.dumps({"spent_usd": 0.01, "limit_usd": 0.5}) + "\n")
        figures = live.RunDirPoller(self.directory).poll()
        self.assertAlmostEqual(figures.spent_usd, 0.01)

    def test_spend_limit_and_nodes_come_from_the_run_files(self):
        figures = live.RunDirPoller(self.directory).poll()
        self.assertEqual((figures.theorem, figures.model, figures.limit_usd), ("Fixture.thm", "fixture-model", 0.5))
        self.assertAlmostEqual(figures.spent_usd, 0.125)
        self.assertEqual([node.id for node in figures.nodes], ["n1", "n2", "n3"])
        self.assertEqual([node.parent for node in figures.nodes], [None, "n1", "n2"])
        best = figures.best
        assert best is not None and figures.reference is not None
        self.assertEqual((best.id, best.score, best.tokens, best.heartbeats), ("n2", 42.5, 410, 1234))
        self.assertEqual(figures.reference.id, "n1")

    def test_unchanged_files_are_not_parsed_again(self):
        poller = live.RunDirPoller(self.directory)
        poller.poll()
        with mock.patch.object(poller.ledger, "load", side_effect=AssertionError("re-read")):
            poller.poll()
        with (self.directory / "ledger.jsonl").open("a") as handle:
            handle.write(json.dumps({"kind": "focus", "proof_id": "aaa"}) + "\n")
        with self.assertRaises(AssertionError), mock.patch.object(poller.ledger, "load", side_effect=AssertionError):
            poller.poll()

    def test_missing_directory_gives_empty_figures(self):
        figures = live.RunDirPoller(self.directory / "absent").poll()
        self.assertEqual((figures.spent_usd, figures.nodes, figures.best), (0.0, [], None))

    def render(self, width: int) -> str:
        view = live.RunView("fixture-run", self.directory, lean="session leased")
        for event in EVENTS:
            view.on_event(event)
        view.add_line("[12:00:00] Pi agent settled")
        view.poll()
        console = Console(record=True, width=width, height=40, color_system=None)
        console.print(view.render(width))
        return console.export_text()

    def test_render_shows_the_key_figures_at_wide_and_narrow_widths(self):
        for width in (60, 140):
            with self.subTest(width=width):
                frame = self.render(width)
                for figure in ("Fixture.thm", "fixture-run", "$0.1250", "25.0%", "42.50", "+32.50", "n2", "n3", "410"):
                    self.assertIn(figure, frame)
                self.assertIn("Pi agent settled", frame)
                self.assertTrue(all(len(line) <= width for line in frame.splitlines()))

    def test_spend_colour_moves_from_green_to_red(self):
        self.assertEqual(live.spend_colour(0.0), "#008000")
        self.assertEqual(live.spend_colour(1.0), "#800000")
        self.assertNotIn(live.spend_colour(0.5), (live.spend_colour(0.0), live.spend_colour(1.0)))


class CampaignViewTests(unittest.TestCase):
    def test_board_tracks_status_and_polled_figures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            specs = [
                {"row": "Fixture.thm", "model": "m", "replicate": 1, "run_id": "run"},
                {"row": "Other.thm", "model": "m", "replicate": 1, "run_id": "other"},
            ]
            write_run(root / "run")
            view = live.CampaignView("pfx", specs, root, 0.5)
            view.run_started(specs[0])
            view.poll()
            console = Console(record=True, width=100, height=40, color_system=None)
            console.print(view.render(100))
            frame = console.export_text()
            self.assertIn("running", frame)
            self.assertIn("queued", frame)
            self.assertIn("n2 42.50", frame)
            self.assertIn("$0.1250", frame)
            view.run_finished(specs[0], 1)
            self.assertEqual((view.by_id["run"].status, view.by_id["run"].exit_code), ("failed", 1))


SPECS = [
    {"row": "Fixture.thm", "model": "m", "replicate": 1, "run_id": "run"},
    {"row": "Fixture.thm", "model": "m", "replicate": 2, "run_id": "run2"},
    {"row": "Other.thm", "model": "m", "replicate": 1, "run_id": "other"},
]
PLAN = live.CampaignPlan(
    runs=3,
    rows=2,
    profile="subscription",
    replicates=2,
    jobs=1,
    limit_usd=0.5,
    planned_usd=1.5,
    commands=[f"arena run --model m --run-id {spec['run_id']} --limit-usd 0.5" for spec in SPECS],
)


def frame(view, width: int) -> str:
    console = Console(record=True, width=width, height=40, color_system=None, file=io.StringIO())
    console.print(view.render(width))
    return console.export_text()


class CampaignPhaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.now = [0.0]
        self.view = live.CampaignView("pfx", SPECS, self.root, 0.5, clock=lambda: self.now[0], plan=PLAN)

    def tearDown(self):
        self.tmp.cleanup()

    def test_plan_and_check_steps_render_at_narrow_and_wide_widths(self):
        view = self.view
        view.step_begin(
            "packet:Fixture.thm", "packet 1/2 Fixture.thm", "building", status="building", row="Fixture.thm"
        )
        self.now[0] = 7
        statuses = {run.spec["run_id"]: run.status for run in view.runs}
        self.assertEqual(statuses, {"run": "building", "run2": "building", "other": "queued"})
        for width in (80, 160):
            with self.subTest(width=width, phase="building"):
                text = frame(view, width)
                for figure in ("3 runs", "2 rows x 2 replicates, profile subscription", "$0.5", "$1.50", "--run-id run2", "7s"):
                    self.assertIn(figure, text)
                self.assertIn("building", text)
                self.assertTrue(all(len(line) <= width for line in text.splitlines()))
        view.step_end("packet:Fixture.thm", True, "certified (18,229 chars)")
        view.step_begin("preflight:m", "preflight m", "", status="preflight", model="m")
        self.now[0] = 19
        view.step_end("preflight:m", False, "preflight failed: no receipt")
        self.assertEqual({run.status for run in view.runs}, {"queued"})
        for width in (80, 160):
            with self.subTest(width=width, phase="checked"):
                text = frame(view, width)
                self.assertIn("✓", text)
                self.assertIn("✗", text)
                self.assertIn("18,229", text)
                self.assertIn("12s", text)  # the preflight step took 7s -> 19s
                self.assertTrue(all(len(line) <= width for line in text.splitlines()))

    def test_plan_commands_fold_away_once_a_run_starts(self):
        self.assertIn("--run-id other", frame(self.view, 160))
        self.view.run_started(SPECS[0])
        self.assertNotIn("--run-id other", frame(self.view, 160))
        self.assertIn("3 runs", frame(self.view, 160))

    def test_status_vocabulary(self):
        view = self.view
        write_run(self.root / "run")
        (self.root / "run" / "result.json").write_text("{}\n")
        for spec in SPECS:
            view.run_started(spec)
        view.run_finished(SPECS[0], 130, stopped=True)  # operator Ctrl+C: the run exits 130 after its summary
        view.run_finished(SPECS[1], 130)  # the same exit without an operator stop is a failure
        view.run_skipped(SPECS[2])
        self.assertEqual([run.status for run in view.runs], ["stopped", "failed", "skipped"])
        text = frame(view, 160)
        self.assertIn("stopped", text)
        self.assertIn("failed (exit 130)", text)
        self.assertIn("3/3 finished", text)
        self.assertIn("$0.1250", text)
        self.assertIn("n2 42.50", text)
        self.assertIn(str(self.root / "run" / "result.json"), text.replace("\n", ""))
        view.run_finished(SPECS[1], 75)
        self.assertEqual(view.by_id["run2"].status, "skipped")  # Lean unhealthy, no model spend
        view.run_finished(SPECS[1], 0, stopped=True)
        self.assertEqual(view.by_id["run2"].status, "done")


class PlainPathTests(unittest.TestCase):
    def test_enabled_needs_a_tty_and_no_opt_out(self):
        tty = SimpleNamespace(isatty=lambda: True)
        with mock.patch.dict(os.environ, {live.PLAIN_ENV: ""}):
            self.assertTrue(live.enabled(stream=tty))
            self.assertFalse(live.enabled(plain=True, stream=tty))
            self.assertFalse(live.enabled(stream=io.StringIO()))
        with mock.patch.dict(os.environ, {live.PLAIN_ENV: "1"}):
            self.assertFalse(live.enabled(stream=tty))
        self.assertIsNone(live.start_run("r", Path("."), plain=True))


if __name__ == "__main__":
    unittest.main()
