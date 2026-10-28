"""Quota math with peak hours, and the lanes builder, on temp ledgers and a fake account config."""

import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from arena_accounts import cli, quota

MODEL = "deepseek-v4.1-flash-or"


def write_run(
    root: Path, name: str, stamps: list[datetime], usd: float = 1.0, agent_dir: str | None = None, evidence: bool = True
) -> Path:
    run = root / name
    run.mkdir(parents=True)
    config = {"model": "gpt-6.1-sol", "worker_model": MODEL}
    if agent_dir:
        config["agent_dir"] = agent_dir
    (run / "run-config.json").write_text(json.dumps(config))
    rows = [
        {"kind": "settle", "id": f"r{i}", "usd": usd, "usage_known": True, "actor_id": "w1", "ts": int(s.timestamp() * 1000)}
        for i, s in enumerate(stamps)
    ]
    # Pi's list cost per call; the settle row's usd is what the run billed (already peak-scaled at settlement).
    if evidence:
        rows += [{"kind": "usage_evidence", "id": f"r{i}", "usage": {"cost": {"total": usd}}} for i in range(len(stamps))]
    (run / "cost-ledger.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return run


def at(day: int, hour: int) -> datetime:
    return datetime(2026, 10, day, hour, 0, tzinfo=UTC)  # 26 Oct 2026 is a Monday, 31 a Saturday


class PeakTests(unittest.TestCase):
    def usage(self, when: datetime) -> float:
        with tempfile.TemporaryDirectory() as tmp:
            run = write_run(Path(tmp), "r", [when])
            return quota.window_usage(quota.run_calls(run), when)["five_hour"]

    def test_weekday_peak_counts_double(self):
        self.assertEqual(self.usage(at(26, 7)), 2.0)

    def test_a_call_without_usage_evidence_counts_its_settled_amount_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = write_run(Path(tmp), "r", [at(26, 7)], usd=2.0, evidence=False)
            self.assertEqual(quota.window_usage(quota.run_calls(run), at(26, 7))["five_hour"], 2.0)

    def test_weekday_off_peak_counts_once(self):
        self.assertEqual(self.usage(at(26, 12)), 1.0)

    def test_weekend_counts_once_inside_the_window(self):
        self.assertEqual(self.usage(at(31, 7)), 1.0)

    def test_calls_outside_the_window_drop_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = write_run(Path(tmp), "r", [at(26, 12), at(26, 20)])
            use = quota.window_usage(quota.run_calls(run), at(26, 21))
        self.assertEqual((use["five_hour"], use["weekly"]), (1.0, 2.0))


class LanesTests(unittest.TestCase):
    def test_exhausted_account_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            now = datetime.now(UTC)
            write_run(root, "r1", [now], usd=5.0, agent_dir="/a1")
            accounts = [
                {"name": "full", "kind": "opencode-go", "agent_dir": "/a1", "limits": {"five_hour": 3}},
                {"name": "free", "kind": "opencode-go", "agent_dir": "/a2", "limits": {"five_hour": 3}},
            ]
            room = cli.open_accounts({"accounts": accounts}, root)
        self.assertEqual(cli.lanes_for(room), [{"name": "free", "agent_dir": "/a2"}])


if __name__ == "__main__":
    unittest.main()
