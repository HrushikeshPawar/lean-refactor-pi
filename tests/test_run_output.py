"""Run output has no live view: Pi events become plain stamped lines on stdout."""

import importlib
import io
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

run_module = importlib.import_module("arena.cli.run")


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


class PlainOutputTests(unittest.TestCase):
    def test_log_event_prints_stamped_plain_lines(self):
        run_module._request_count = run_module._tool_result_count = run_module._retry_count = 0
        run_module._tool_started.clear()
        output = io.StringIO()
        with redirect_stdout(output):
            for event in EVENTS:
                run_module.log_event(event)
        lines = [re.sub(r"^\[\d\d:\d\d:\d\d\] ", "", line) for line in output.getvalue().splitlines()]
        self.assertTrue(all(re.match(r"^\[\d\d:\d\d:\d\d\] ", line) for line in output.getvalue().splitlines()))
        self.assertEqual(
            lines,
            [
                "compile started drafts=1 base=n1",
                "provider response #1 model toolUse output=100 cache-read=900 cache-write=50; tool-results=0; retries=0",
                "compile in 0.0s: ok",
                "provider retry 1/3: overloaded",
                "provider response #2 model stop output=20 cache-read=100 cache-write=0; tool-results=1; retries=1",
                "tool result #2 search ok",
                "Pi agent settled",
            ],
        )

    def test_ctrl_c_before_pi_starts_exits_130_without_a_traceback(self):
        errors = io.StringIO()
        with (
            mock.patch.object(run_module, "run", side_effect=KeyboardInterrupt),
            mock.patch.object(run_module, "stop_lean_session") as release,
            redirect_stderr(errors),
        ):
            code = run_module.execute(run_module.RunOptions(agent_dir=Path("/tmp"), profile="openrouter", theorem="t", run_id="r"))
        self.assertEqual(code, 130)
        release.assert_called_once()
        self.assertIn("interrupted before Pi started", errors.getvalue())
        self.assertNotIn("Traceback", errors.getvalue())


class CampaignProgressTests(unittest.TestCase):
    def test_progress_prints_plain_lines(self):
        from arena.cli import campaigns

        raw = io.StringIO()
        with redirect_stdout(raw), mock.patch("time.strftime", return_value="12:00:00"):
            progress = campaigns.Progress()
            progress.event("start  run")
            progress.step_begin("k", "label", "detail", "packet 1/1 A: building")
            progress.step_end("k", True, "detail", None)
            progress.plain("preflight: skipped")
        self.assertEqual(raw.getvalue(), "12:00:00 start  run\npacket 1/1 A: building\npreflight: skipped\n")


if __name__ == "__main__":
    unittest.main()
