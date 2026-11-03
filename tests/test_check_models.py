"""`arena check-models` with the preflight run and OpenRouter faked: no process starts and no network call is made."""

import json
from importlib import import_module

check_models = import_module("arena.cli.check_models")
BILLS = {"resp-gpt-6.1-sol-or": 0.000300, "resp-deepseek-v4.1-flash-or": 0.000021}


def fake_preflight(profile, agent_dir, runs_root, timeout=600):
    model = check_models.models.load()["profiles"][profile]["orchestrator"]
    run = runs_root / "pi-budget" / f"check-{profile}"
    run.mkdir(parents=True)
    usage = {"input": 100, "output": 10, "cacheRead": 0, "cost": {"total": BILLS[f"resp-{model}"]}}
    row = {"kind": "usage_evidence", "response_id": f"resp-{model}", "usage_known": True, "usage": usage}
    (run / "cost-ledger.jsonl").write_text(json.dumps(row) + "\n")
    return 0, "Spent $0.0003 of the $0.2 limit"


def test_check_models_passes_then_fails_on_mismatch_and_missing_key(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(check_models, "pi_version", lambda: "1.4.0")
    monkeypatch.setattr(check_models, "preflight", fake_preflight)
    options = check_models.CheckModelsOptions(agent_dir=tmp_path)

    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-value")
    monkeypatch.setattr(check_models, "http_get", lambda url, key: (200, {"data": {"total_cost": BILLS[url.rsplit("=", 1)[1]]}}))
    assert check_models.execute(options, []) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "pi 1.4.0; OPENROUTER_API_KEY from environment"
    assert "secret-value" not in out and out.rstrip().endswith("PASS")
    assert "gpt-6.1-sol-or" in out and "deepseek-v4.1-flash-or" in out

    monkeypatch.setattr(check_models, "http_get", lambda url, key: (200, {"data": {"total_cost": 1.0}}))
    assert check_models.execute(options, ["OPENROUTER_API_KEY"]) == 1
    out = capsys.readouterr().out
    assert "from .env" in out and "differs from billed" in out

    monkeypatch.setattr(check_models, "http_get", lambda url, key: (402, {}))
    assert check_models.execute(options, []) == 1
    assert "HTTP 402" in capsys.readouterr().out

    monkeypatch.delenv("OPENROUTER_API_KEY")
    assert check_models.execute(options, []) == 1
    assert "set OPENROUTER_API_KEY in .env" in capsys.readouterr().out
