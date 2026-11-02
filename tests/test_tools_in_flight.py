import os

from arena import run_control


def test_stop_waits_for_live_tool_and_ignores_dead_ones(tmp_path):
    marks = tmp_path / "tools-in-flight"
    marks.mkdir()
    (marks / "999999999").write_text("")  # no such process: a stale mark
    assert run_control.wait_tools_in_flight(tmp_path, 0)
    assert not (marks / "999999999").exists()
    with run_control.tool_in_flight(tmp_path):
        assert (marks / str(os.getpid())).exists()
        assert not run_control.wait_tools_in_flight(tmp_path, 0)
    assert run_control.wait_tools_in_flight(tmp_path, 0)
