"""Resume auto-repairs and `arena campaign --resume` discovery, on tiny temp run dirs."""

import json
from pathlib import Path
from unittest.mock import patch

from arena import orchestration, resume_repair, run_control
from arena.cli import campaigns
from tests.graph_support import stamp_run


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_limit_below_recorded_is_raised_to_recorded(tmp_path):
    stamp_run(tmp_path, limit_usd=2.5)
    assert resume_repair.effective_limit(2.5, 1.0) == 2.5
    assert resume_repair.effective_limit(2.0, 2.5) == 2.5
    repairs = resume_repair.fix_limit(tmp_path, 1.0)
    assert repairs[0]["used"] == 2.5
    assert _lines(tmp_path / "repairs.jsonl")[0]["repair"] == "limit"
    assert resume_repair.fix_limit(tmp_path, 3.0) == []


def test_skill_hash_is_updated_and_old_config_backed_up(tmp_path):
    stamp_run(tmp_path, skill={"sha256": "old"})
    repairs = resume_repair.fix_skill_hash(tmp_path)
    data = json.loads((tmp_path / "run-config.json").read_text())
    assert data["skill"]["sha256"] == resume_repair.skill_hash() != "old"
    backup = tmp_path / repairs[0]["backup"]
    assert json.loads(backup.read_text())["skill"]["sha256"] == "old"
    assert resume_repair.fix_skill_hash(tmp_path) == []


def test_intent_ownership_without_process_gets_not_spawned_row(tmp_path):
    stamp_run(tmp_path)
    delegation = {"type": "delegation", "operation_id": "op", "run_id": "r", "actor_id": "a", "job_id": "j1",
                  "activation_id": "act1", "state": "launching", "worker_session_id": "s", "task": "t"}
    with patch.object(run_control, "committed_operation_ids", return_value={"op"}):
        (tmp_path / "ledger.jsonl").write_text(json.dumps(delegation) + "\n")
        run_control_lock = run_control.control_lock(tmp_path)
        with run_control_lock:
            orchestration._append_ownership(tmp_path, delegation, phase="intent", generation="g", session_path="p")
        with patch.object(resume_repair, "_process_exists", return_value=True):
            assert resume_repair.fix_not_spawned(tmp_path) == []
            assert "ownership stuck at intent" in resume_repair.remaining_blockers(tmp_path)[0]
        repairs = resume_repair.fix_not_spawned(tmp_path)
        assert repairs[0]["repair"] == "not_spawned"
        assert orchestration._ownership_rows(tmp_path, "act1")[-1]["phase"] == "not_spawned"
        assert orchestration._reconcile_owned(tmp_path, delegation, None, None) is True
        assert resume_repair.remaining_blockers(tmp_path) == []


def test_trace_request_id_is_corrected_to_the_ledgers(tmp_path):
    stamp_run(tmp_path)
    (tmp_path / "cost-ledger.jsonl").write_text(
        json.dumps({"kind": "usage_evidence", "response_id": "resp", "request_id": "req-ledger"}) + "\n"
    )
    trace = [{"kind": "response", "response_id": "resp", "request_id": "req-wrong", "id": "x"},
             {"kind": "request", "id": "other"}]
    (tmp_path / "trace-journal.jsonl").write_text("\n".join(json.dumps(row) for row in trace) + "\n")
    repairs = resume_repair.fix_trace_request_ids(tmp_path)
    assert repairs[0]["new"] == "req-ledger"
    assert _lines(tmp_path / "trace-journal.jsonl")[0]["request_id"] == "req-ledger"
    assert _lines(tmp_path / repairs[0]["backup"])[0]["request_id"] == "req-wrong"
    assert resume_repair.fix_trace_request_ids(tmp_path) == []


def test_dead_tools_in_flight_marks_are_cleared(tmp_path):
    stamp_run(tmp_path)
    marks = tmp_path / "tools-in-flight"
    marks.mkdir()
    (marks / "999999999").write_text("")
    assert resume_repair.fix_tools_in_flight(tmp_path)[0]["cleared"] == 1
    assert not list(marks.glob("*"))


def test_repair_run_reports_and_logs_everything(tmp_path):
    stamp_run(tmp_path, skill={"sha256": "old"})
    repairs, blockers = resume_repair.repair_run(tmp_path, 1.0)
    assert [item["repair"] for item in repairs] == ["limit", "skill_hash"]
    assert blockers == []
    assert [row["repair"] for row in _lines(tmp_path / "repairs.jsonl")] == ["limit", "skill_hash"]


def _run(root: Path, name: str, theorem: str, spent: float, reason: str | None, limit: float = 2.5) -> None:
    directory = stamp_run(root / name, theorem=theorem, limit_usd=limit)
    if reason:
        (directory / "result.json").write_text(json.dumps({"stop_reason": reason}))
    (directory / "control.jsonl").write_text("")


def test_discovery_resumes_stopped_runs_starts_missing_rows_and_skips_capped(tmp_path):
    _run(tmp_path, "px-a-r1", "A", 1.0, "interrupted")
    _run(tmp_path, "px-b-r1", "B", 2.6, "spend_threshold")
    _run(tmp_path, "px-c-r1", "C", 0.1, None)
    (tmp_path / "px-campaign").mkdir()
    view = {"total": "0.5", "stop_reason": None}
    with (
        patch.object(campaigns, "RUNS", tmp_path),
        patch.object(run_control, "observed_spend", return_value=view),
    ):
        resume, fresh, done = campaigns.discover_runs("px", ["A", "B", "C", "D"])
    assert resume == ["px-a-r1", "px-c-r1"]
    assert fresh == ["D"]
    assert done == ["B"]
