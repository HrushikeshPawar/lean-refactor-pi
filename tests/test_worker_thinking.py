import json

from arena import pi_rpc
from arena.models import load


def _argv(tmp_path, model):
    (tmp_path / "run-config.json").write_text(json.dumps({"run_schema": "v10", "theorem": "demo"}))
    launch = pi_rpc.worker_launch(
        tmp_path, run_id="run", worker_actor_id="worker", worker_session_id="s", job_id="job",
        activation_id="activation", anchor={"node": "n1"}, model=model,
    )
    return launch["argv"]


def test_subscription_worker_launches_at_low(tmp_path):
    argv = _argv(tmp_path, "deepseek-v4.1-flash")
    assert argv[argv.index("--thinking") + 1] == "low"


def test_openrouter_worker_launches_at_medium(tmp_path):
    argv = _argv(tmp_path, "deepseek-v4.1-flash-or")
    assert argv[argv.index("--thinking") + 1] == "medium"


def test_every_profile_worker_declares_worker_thinking():
    config = load()
    for profile in config["profiles"].values():
        assert config["models"][profile["worker"]]["worker_thinking"] in config["thinking"]["levels"]


def test_run_config_reads_worker_thinking(tmp_path):
    from arena.run_dir import open_run

    (tmp_path / "run-config.json").write_text(
        json.dumps({"run_schema": "v10", "thinking": "high", "worker_thinking": "low"})
    )
    config = open_run(tmp_path)
    assert (config.thinking, config.worker_thinking) == ("high", "low")
