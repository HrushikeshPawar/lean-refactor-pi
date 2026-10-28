"""A provider refusal recorded with $0 and no response id is not missing spend."""

import json
from tempfile import TemporaryDirectory

from arena import recovery_usage
from tests.graph_support import stamp_run


def _session(directory, message):
    saved = directory / "session"
    saved.mkdir()
    (saved / "retained.jsonl").write_text(json.dumps({
        "type": "message", "id": "entry", "message": message,
    }) + "\n")


def test_a_zero_cost_refusal_without_a_response_id_is_not_a_recovery_issue():
    with TemporaryDirectory() as tmp:
        directory = stamp_run(tmp)
        _session(directory, {
            "role": "assistant", "content": [], "stopReason": "error",
            "errorMessage": "You have hit your ChatGPT usage limit (offline fixture)",
            "usage": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "totalTokens": 0,
                      "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0, "total": 0}},
        })
        _journals, sessions = recovery_usage.retained_evidence(directory)
        result = recovery_usage.reconcile_usage(directory, _journals, sessions, set())
        assert result["issues"] == []


def test_uncorrelated_nonzero_session_usage_stays_a_recovery_issue():
    with TemporaryDirectory() as tmp:
        directory = stamp_run(tmp)
        _session(directory, {
            "role": "assistant", "usage": {"totalTokens": 4, "cost": {"total": 0.02}},
        })
        _journals, sessions = recovery_usage.retained_evidence(directory)
        result = recovery_usage.reconcile_usage(directory, _journals, sessions, set())
        assert result["issues"] == [{
            "recovery_issue": "uncorrelated_session_usage",
            "path": str(directory / "session" / "retained.jsonl"),
            "entry_id": "entry",
        }]
