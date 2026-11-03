"""The hub poll must not rebuild every run's price table or re-read every run on each request."""

from unittest import mock

from arena_dashboard import serve


def test_hub_row_state_skips_skeleton(tmp_path):
    with mock.patch("arena.campaign.state", return_value={}) as state:
        from arena_dashboard.viewer_data import _run_state

        _run_state("some-run", tmp_path)
    state.assert_called_once_with("some-run", skeleton=False)


def test_card_json_is_memoized_and_rebuilt_as_finished_when_result_appears(tmp_path):
    serve._MEMO.clear()
    calls = []

    def card(run_id, langfuse):
        calls.append(run_id)
        return {"run_id": run_id, "finished": (tmp_path / "result.json").is_file()}

    with mock.patch.object(serve, "run_card", side_effect=card):
        live = serve.card_json("memo-run", None)
        assert serve.card_json("memo-run", None) == live and calls == ["memo-run"]
        (tmp_path / "result.json").write_text("{}")
        serve._MEMO[("card", "memo-run")] = (serve.time.monotonic() - serve.MEMO_SECONDS - 1, live)
        assert b'"finished": true' in serve.card_json("memo-run", None)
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


def test_finished_payload_is_served_from_disk_until_stamps_change(tmp_path):
    root = tmp_path / "root"
    run = root / "pi-budget" / "disk-payload"
    run.mkdir(parents=True)
    (run / "result.json").write_text('{"stop_reason": "done"}')
    (run / "ledger.jsonl").write_text("")
    builds = []

    def build():
        builds.append(1)
        return {"n": len(builds)}

    with mock.patch("arena.engine.RUNS_ROOT", root), mock.patch.object(serve, "run_dir", return_value=run):
        serve._MEMO.clear()
        first = serve.memo_json("graph", "disk-payload", build)
        assert (root / "cache" / "dashboard" / "disk-payload.graph.json").is_file()
        serve._MEMO.clear()  # a new process
        assert serve.memo_json("graph", "disk-payload", build) == first and len(builds) == 1
        (run / "ledger.jsonl").write_text('{"kind": "init"}\n')
        serve._MEMO.clear()
        assert serve.memo_json("graph", "disk-payload", build) == b'{"n": 2}'
        path = root / "cache" / "dashboard" / "disk-payload.graph.json"
        path.write_bytes(b"corrupt")
        serve._MEMO.clear()
        assert serve.memo_json("graph", "disk-payload", build) == b'{"n": 3}' and b"corrupt" not in path.read_bytes()
        (run / "result.json").unlink()  # live again: never persisted
        path.unlink()
        serve._MEMO.clear()
        serve.memo_json("graph", "disk-payload", build)
        assert not path.exists()
    serve._MEMO.clear()
