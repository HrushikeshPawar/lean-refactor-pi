import json
import re

from arena import engine
from arena.submit import ledger
from arena.submit.budget import write_tables


def test_budget_table_totals(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "RUNS_ROOT", tmp_path)
    directory = tmp_path / "submission" / "s"
    directory.mkdir(parents=True)
    problems = {"a": {"spend_usd": 1.0}, "b": {"spend_usd": 2.5}, "c": {"spend_usd": 0.5}}
    (directory / "provenance.json").write_text(json.dumps({"problems": problems}))
    md, tex = write_tables("s")
    text = md.read_text()
    assert "| **Total** | 4.0000 |" in text
    assert "| **Mean per problem** | 1.3333 |" in text
    assert "| **Maximum per problem** | 2.5000 |" in text
    assert "Total & 4.0000" in tex.read_text()


def test_calls_record_provider_and_lane_name(tmp_path):
    run = tmp_path / "r1"
    run.mkdir()
    config = {"model": "gpt-6.1-sol", "worker_model": "deepseek-v4.1-flash", "agent_dir": "/home/x/.secret/lane-a"}
    (run / "run-config.json").write_text(json.dumps(config))
    calls, _ = ledger._calls(["r1"], tmp_path, "r1", set())
    call = calls[0]
    assert call["provider"] == "openai"
    assert call["worker_provider"] == "opencode-go"
    assert call["agent_dir"] == "lane-a"
    assert not re.search(r"sk-|Bearer|api[_-]?key|/home/", json.dumps(call), re.I)


def test_budget_table_name_defaults_to_final(tmp_path, monkeypatch):
    from arena.cli import _tree

    monkeypatch.setattr(engine, "RUNS_ROOT", tmp_path)
    directory = tmp_path / "submission" / "final"
    directory.mkdir(parents=True)
    (directory / "provenance.json").write_text(json.dumps({"problems": {"a": {"spend_usd": 1.0}}}))
    assert _tree.submit_budget_table() == 0
    assert (directory / "budget.md").exists()
