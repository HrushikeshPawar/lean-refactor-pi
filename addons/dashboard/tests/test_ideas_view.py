import json

from arena_dashboard.ideas_view import ideas_block


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_ideas_block_rows_cards_rejected_and_spend(tmp_path):
    _write(tmp_path / "ideas.jsonl", [
        {"marker": [1]},
        {"id": "i1", "ts": 1010.0, "actor": "sol", "role": "sol", "node": "n2", "parent": "n1", "move": "m", "status": "win", "new_best": True, "kind": "structure"},
        {"id": "i2", "ts": 1020.0, "actor": "w1", "job": "job1", "role": "trim", "node": "n3", "parent": "n2", "move": "k", "status": "failed", "kind": "structure"},
    ])
    _write(tmp_path / "ledger.jsonl", [
        {"ts": 1005.0, "kind": "card_shown", "actor": "w1", "card": "S1-x", "how": "brief", "best": "n1"},
        {"ts": 1006.0, "kind": "rejected", "actor": "w1", "tool": "read", "code": "bad_ref", "reason": "r"},
    ])
    cost = [{"kind": "settle", "id": "a", "actor_id": "sol", "usd": "0.2"}, {"kind": "settle", "id": "b", "actor_id": "w1", "usd": "0.1"}]
    out = ideas_block(tmp_path, 1000.0, cost)
    assert [r["id"] for r in out["rows"]] == ["i1", "i2"]
    assert out["summary"]["wins"] == 1 and out["summary"]["new_bests"] == 1
    assert out["rows"][1]["cards"][0]["card"] == "S1-x" and out["rows"][0]["cards"] == []
    assert out["card_uses"] == {"S1-x": 1} and out["rejected"][0]["code"] == "bad_ref"
    sol = out["spend_by_actor"][0]
    assert sol["actor"] == "sol" and sol["usd_per_win"] == 0.2 and sol["usd_per_best"] == 0.2


def test_ideas_block_empty_run(tmp_path):
    out = ideas_block(tmp_path, None, [])
    assert out["rows"] == [] and out["summary"]["attempts"] == 0
