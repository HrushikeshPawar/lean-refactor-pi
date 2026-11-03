"""The hub poll must not rebuild every run's price table or re-read every run on each request."""

from unittest import mock

from arena_dashboard import serve


def test_hub_row_state_skips_skeleton(tmp_path):
    with mock.patch("arena.campaign.state", return_value={}) as state:
        from arena_dashboard.viewer_data import _run_state

        _run_state("some-run", tmp_path)
    state.assert_called_once_with("some-run", skeleton=False)


def test_card_json_is_memoized_and_finished_runs_last_longer(tmp_path):
    serve._MEMO.clear()
    (tmp_path / "result.json").write_text("{}")
    calls = []
    with (
        mock.patch.object(serve, "run_dir", return_value=tmp_path),
        mock.patch.object(serve, "run_card", side_effect=lambda run_id, langfuse: calls.append(run_id) or {"run_id": run_id}),
    ):
        first = serve.card_json("memo-run", None)
        assert serve.card_json("memo-run", None) == first
        assert calls == ["memo-run"]
        (tmp_path / "result.json").unlink()
        serve._MEMO.clear()
        serve.card_json("memo-run", None)
        key = ("card", "memo-run")
        assert serve._MEMO[key][1] == first
    serve._MEMO.clear()


def test_finished_run_row_is_built_once_until_its_files_change(tmp_path):
    from arena_dashboard import viewer_data

    (tmp_path / "result.json").write_text('{"stop_reason": "done"}')
    (tmp_path / "ledger.jsonl").write_text("")
    with mock.patch.object(viewer_data, "_build_row", wraps=viewer_data._build_row) as build:
        first = viewer_data.hub_row("frozen-run", tmp_path, "c", now=1000.0)
        again = viewer_data.hub_row("frozen-run", tmp_path, "c", now=2000.0)
        assert first["finished"] and again == first and build.call_count == 1
        (tmp_path / "ledger.jsonl").write_text('{"kind": "init", "ts": 1}\n')
        viewer_data.hub_row("frozen-run", tmp_path, "c", now=3000.0)
        assert build.call_count == 2


def test_finished_row_survives_a_restart_via_disk_cache(tmp_path):
    from arena_dashboard import viewer_data

    root = tmp_path / "root"
    run = root / "pi-budget" / "disk-run"
    run.mkdir(parents=True)
    (run / "result.json").write_text('{"stop_reason": "done"}')
    (run / "ledger.jsonl").write_text("")
    with mock.patch("arena.engine.RUNS_ROOT", root):
        first = viewer_data.hub_row("disk-run", run, "c", now=1000.0)
        assert (root / "cache" / "dashboard" / "disk-run.json").is_file()
        viewer_data._FROZEN.clear()  # a new process
        with mock.patch.object(viewer_data, "_build_row", side_effect=AssertionError("ledger parsed")):
            again = viewer_data.hub_row("disk-run", run, "c", now=1000.0)
        assert again == first
        viewer_data._FROZEN.clear()
        (run / "ledger.jsonl").write_text('{"kind": "init", "ts": 1}\n')  # stamps differ
        with mock.patch.object(viewer_data, "_build_row", wraps=viewer_data._build_row) as build:
            viewer_data.hub_row("disk-run", run, "c", now=1000.0)
        assert build.call_count == 1
        (root / "cache" / "dashboard" / "disk-run.json").write_text("{corrupt")
        viewer_data._FROZEN.clear()
        assert viewer_data.hub_row("disk-run", run, "c", now=1000.0)["finished"]
