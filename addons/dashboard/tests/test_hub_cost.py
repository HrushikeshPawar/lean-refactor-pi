"""The hub poll must not rebuild every run's price table or re-read every run on each request."""

from unittest import mock

from arena_dashboard import serve


def test_hub_row_state_skips_skeleton():
    with mock.patch("arena.campaign.state", return_value={}) as state:
        from arena_dashboard.viewer_data import _run_state

        _run_state("some-run")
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
