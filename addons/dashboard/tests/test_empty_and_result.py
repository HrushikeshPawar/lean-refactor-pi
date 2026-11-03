import json

from arena_dashboard.graph_state import graph_state
from arena_dashboard.viewer_data import run_end

from arena import campaign


def test_empty_run_payload_has_every_key(tmp_path, monkeypatch):
    monkeypatch.setattr(campaign, "RUNS_ROOT", tmp_path)
    (tmp_path / "r1").mkdir()
    (tmp_path / "r1" / "ledger.jsonl").write_text("")
    empty = graph_state("r1")
    assert empty["timeline"] == [] and empty["nodes"] == [] and empty["theorem"] == ""
    assert {"routes", "probes", "actors", "job_log", "experiments", "route_progress"} <= set(empty)


def test_result_json_marks_run_finished(tmp_path):
    assert run_end(tmp_path)["finished"] is False
    (tmp_path / "result.json").write_text(json.dumps({"stop_reason": "spend_threshold"}))
    end = run_end(tmp_path)
    assert end["finished"] and end["stop_label"] == "stopped · budget"
