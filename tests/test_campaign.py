"""Offline tests for the campaign driver and comparison report: no Pi, Lean or network."""

import contextlib
import functools
import importlib
import io
import json
import os
import signal
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

rc = importlib.import_module("arena.cli.campaigns")


def fixture_summary(proxy, spent=0.05, stop="model_stopped"):
    best = {"candidate": "#2", "proof_id": "c2", "score": proxy, "tokens": 50, "heartbeats": 100} if proxy is not None else None
    return {"stop_reason": stop, "spent_usd": spent, "best": best}


def write_run(root: Path, run_id: str, proxy_helper: bool):
    directory = root / run_id
    (directory / "proofs").mkdir(parents=True)
    events = [
        {"kind": "candidate", "proof_id": "c1", "origin": "original"},
        {"kind": "candidate", "proof_id": "c2", "origin": "model"},
    ]
    (directory / "ledger.jsonl").write_text("\n".join(json.dumps(e) for e in events))
    (directory / "proofs" / "c2.lean").write_text(
        ("lemma helper : True := trivial\n" if proxy_helper else "") + "theorem t : True := by trivial\n"
    )
    return directory


class RuntimeQueueTests(unittest.TestCase):
    def test_queue_age_advances_for_all_pending_jobs_before_selection(self):
        from arena import campaign

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.object(campaign, "RUNS_ROOT", root / "runs"), contextlib.redirect_stderr(io.StringIO()):
                directory = campaign.run_dir("queue-age")
                with mock.patch.object(campaign.time, "time", return_value=100.0):
                    campaign._mark_queued(directory, [], "autocheck", "full", ["first", "second"])
                history = campaign.events(directory)
                queued = campaign._mark_queued(directory, history, "autocheck", "full", ["first", "second"])
                self.assertEqual(set(queued), {"first", "second"})
                self.assertEqual(campaign._queue_age(queued["second"], now=105.0), 5.0)

    def test_full_job_queue_age_uses_fast_result_even_if_checker_sees_it_later(self):
        from arena import campaign

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with mock.patch.object(campaign, "RUNS_ROOT", root / "runs"), contextlib.redirect_stderr(io.StringIO()):
                directory = campaign.run_dir("full-queue-age")
                directory.mkdir(parents=True)
                (directory / "ledger.jsonl").write_text(
                    "\n".join(
                        json.dumps(row)
                        for row in (
                            {"kind": "candidate", "proof_id": "candidate-a", "ts": 100.0},
                            {"kind": "evaluation", "proof_id": "candidate-a", "mode": "fast", "ts": 120.0},
                        )
                    )
                    + "\n"
                )
                with mock.patch.object(campaign.time, "time", return_value=150.0):
                    queued = campaign._mark_queued(
                        directory, campaign.events(directory), "autocheck", "full", ["candidate-a"]
                    )["candidate-a"]
                    self.assertEqual(campaign._queue_age(queued), 30.0)
                logged = campaign.events(directory)[-1]
                self.assertEqual(logged["ts"], 150.0)
                self.assertEqual(logged["eligible_ts"], 120.0)
                self.assertEqual(logged["eligibility_source"], "fast_evaluation")


class PlanTests(unittest.TestCase):
    def test_dry_run_prints_plan_and_planned_spend_without_spending(self):
        out = io.StringIO()
        with (
            mock.patch("subprocess.run") as run,
            mock.patch.object(rc.engine, "problem", side_effect=lambda name: {"source": name, "version_info": []}),
            contextlib.redirect_stdout(out),
        ):
            code = rc.cli_execute(
                rc.CampaignOptions(
                    agent_dir=Path("/tmp"),
                    prefix="p",
                    rows="A.b,C.d",
                    profile="openrouter",
                    limit_usd=0.10,
                    replicates=3,
                    cards=False,
                    code_mode="off",
                    all_toolchains=False,
                    dry_run=True,
                    show_commands=True,
                )
            )
        self.assertEqual(code, 0)
        run.assert_not_called()
        text = out.getvalue()
        self.assertIn("6 runs", text)
        self.assertIn("planned spend $0.60", text)
        self.assertIn("--limit-usd 0.1", text)

    def test_bare_campaign_plans_every_benchmark_row_with_the_submission_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Path(tmp) / "b.jsonl"
            bench.write_text('{"name": "A.b", "version_info": []}\n{"name": "C.d", "version_info": []}\n')
            out = io.StringIO()
            with (
                mock.patch.dict(os.environ, {}),
                mock.patch.object(rc.engine, "problem", side_effect=lambda name: {"name": name, "source": name, "version_info": []}),
                contextlib.redirect_stdout(out),
            ):
                code = rc.cli_execute(rc.CampaignOptions(benchmark=bench, dry_run=True, show_commands=True, agent_dir=Path(tmp)))
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("2 runs (2 rows x 1 replicates, profile openrouter, 1 lane(s) at a time)", text)
        self.assertIn("--limit-usd 2.9 --thinking high --cards --code-mode sol --all-toolchains", text)

    def test_default_dry_run_is_a_short_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            bench = Path(tmp) / "b.jsonl"
            bench.write_text("".join(f'{{"name": "A.r{i}", "version_info": []}}\n' for i in range(5)))
            out = io.StringIO()
            with (
                mock.patch.object(rc.engine, "problem", side_effect=lambda name: {"name": name, "source": name, "version_info": []}),
                mock.patch.object(rc, "machine_readings", return_value=(8, 4, 8.0, 15.0)),
                contextlib.redirect_stdout(out),
            ):
                code = rc.cli_execute(rc.CampaignOptions(benchmark=bench, dry_run=True, agent_dir=Path(tmp)))
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("Machine: 8 CPUs (4 cores), 8.0 GB memory available, 15 GB free disk", text)
        self.assertIn("Suggested: 1 run at a time with 2 Lean workers (the defaults). 2 runs at once need 11+ CPUs and 41+ GB available, so keep --jobs 1", text)
        self.assertIn("Warning: only 8.0 GB memory available (under 12 GB); only 15 GB free disk (under 20 GB)", text)
        self.assertIn("Plan: 5 rows from", text)
        self.assertIn("Budget: $2.90 per run, at most $14.50 in total", text)
        self.assertIn("(+2 more)", text)
        self.assertIn("--show-commands", text)
        self.assertNotIn("arena run --profile", text)

    def test_replicates_are_sequential_and_ids_distinct(self):
        specs = rc.plan("p", ["A", "B"], "openrouter", 2)
        self.assertEqual([s["replicate"] for s in specs], [1, 2, 1, 2])
        self.assertEqual(len({s["run_id"] for s in specs}), 4)
        self.assertEqual(rc.worst_case_usd(specs, 0.1), 0.4)
        with self.assertRaises(ValueError):
            rc.plan("p", ["A"], "not-a-profile", 1)

    def test_apostrophe_row_name_gives_valid_run_id(self):
        spec = rc.plan("p", ["fundamental_theorem'"], "openrouter", 1)[0]
        self.assertRegex(spec["run_id"], r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")


class ColdVerificationTests(unittest.TestCase):
    def test_v8_inconclusive_cold_uses_certified_fallback(self):
        from arena import campaign
        from tests.test_cold_outcomes import admit_fixture_proof

        proof_a = "theorem t : True := by\n  exact True.intro\n"
        proof_b = "theorem t : True := by\n  trivial\n"
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            proofs = directory / "proofs"
            proofs.mkdir()
            (proofs / "higher.lean").write_text(proof_a)
            (proofs / "lower.lean").write_text(proof_b)
            admit_fixture_proof(directory, "higher")
            admit_fixture_proof(directory, "lower")
            original = (proofs / "higher.lean").read_bytes()

            def full(score: float) -> dict:
                return {
                    "ok": True,
                    "mode": "full",
                    "tokens": 4,
                    "heartbeat": 10,
                    "compat": {"v1": {"passed": True, "heartbeats": 10, "lean": {"path": "session"}}},
                    "metrics": {"proxy": score},
                }

            history = [
                {"kind": "problem", "theorem": "T", "versions": [["v1", "c1"]]},
                {"kind": "candidate", "proof_id": "higher", "origin": "model"},
                {"kind": "evaluation", "proof_id": "higher", "mode": "full", "result": full(90)},
                {"kind": "candidate", "proof_id": "lower", "origin": "model"},
                {"kind": "evaluation", "proof_id": "lower", "mode": "full", "result": full(70)},
                {
                    "kind": "cold_verification",
                    "proof_id": "lower",
                    "confirmed": True,
                    "outcome": "passed",
                    "passed": {"v1": True},
                    "mode": "cold",
                    "cold_heartbeats": 10,
                    "recorded_heartbeats": 10,
                },
            ]
            (directory / "ledger.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in history)
            )
            seen = []

            def timeout(_name, proof, _mode, **_kwargs):
                seen.append(proof)
                return {
                    "ok": True,
                    "mode": "full",
                    "compat": {
                        "v1": {
                            "passed": False,
                            "timeout": True,
                            "error": "Lean timed out",
                            "diagnostics": ["clock"],
                        }
                    },
                    "heartbeat": None,
                }

            with (
                mock.patch.object(campaign, "run_dir", return_value=directory),
                mock.patch.object(campaign.lean_health, "tripped", return_value=None),
                mock.patch.object(campaign, "lean_lock", return_value=contextlib.nullcontext()),
                mock.patch.object(campaign, "force_cold", return_value=contextlib.nullcontext()),
                mock.patch.object(campaign, "_evaluate", side_effect=timeout),
                mock.patch.object(campaign, "problem", return_value={"name": "T", "version_info": [{"v1": "c1"}]}),
                mock.patch.object(campaign, "run_versions", return_value=[("v1", "c1")]),
            ):
                identity, _proof, error = campaign._cold_input(directory, history, "lower", 10)
                self.assertIsNone(error)
                history[-1].update(identity)
                (directory / "ledger.jsonl").write_text("".join(json.dumps(row) + "\n" for row in history))
                answer = campaign.submission("run")
                retry = campaign.cold_verify("run", {"id": "higher", "heartbeats": 10})

            self.assertEqual(answer["proof_id"], "lower")
            self.assertNotIn("rejected_on_cold", answer)
            pending = answer["pending_checks"]
            self.assertEqual(pending[0]["proof_id"], "higher")
            self.assertEqual(pending[0]["outcome"], "inconclusive")
            self.assertEqual(pending[0]["cause"], "timeout")
            self.assertEqual(seen, [proof_a, proof_a])
            self.assertEqual(retry["outcome"], "inconclusive")
            self.assertEqual(retry["proof_id"], "higher")
            self.assertEqual(retry["mode"], "cold")
            self.assertIn("clock", json.dumps(retry.get("compat")))
            self.assertEqual((proofs / "higher.lean").read_bytes(), original)
            kinds = [json.loads(line)["kind"] for line in (directory / "ledger.jsonl").read_text().splitlines()]
            self.assertEqual(kinds.count("candidate"), 2)
            self.assertGreaterEqual(kinds.count("cold_verification"), 3)


class GateTests(unittest.TestCase):
    def test_packet_failure_aborts_before_any_run(self):
        def packet(row):
            if row == "bad":
                raise ValueError("required sections absent: Goal")
            return "packet " + row

        with self.assertRaisesRegex(rc.CampaignAbort, "bad.*required sections absent"):
            rc.check_packets(["ok", "bad"], packet)
        self.assertEqual(set(rc.check_packets(["ok"], packet)), {"ok"})

    def test_main_aborts_without_creating_runs_when_gate_fails(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp)
            with (
                mock.patch.object(rc, "RUNS", runs),
                mock.patch.object(rc.scheduler, "LOCK_PATH", runs / "campaign.lock"),
                mock.patch.object(rc, "check_indexes"),
                mock.patch.object(rc, "check_packets", side_effect=rc.CampaignAbort("boom")),
                mock.patch.object(rc.engine, "problem", return_value={"source": "A", "version_info": []}),
                mock.patch.object(rc, "execute") as execute,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err),
            ):
                code = rc.cli_execute(
                    rc.CampaignOptions(agent_dir=Path("/tmp"), prefix="zz-offline-test", rows="A", profile="openrouter", replicates=1, all_toolchains=False)
                )
            self.assertFalse((runs / "zz-offline-test-campaign").exists())
            execute.assert_not_called()
        self.assertEqual(code, 1)
        self.assertIn("aborted before any paid run", err.getvalue())

    def _main_with_index(self, index_path):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            runs = Path(tmp)
            with (
                mock.patch.object(rc, "RUNS", runs),
                mock.patch.object(rc.scheduler, "LOCK_PATH", runs / "campaign.lock"),
                mock.patch("arena.index.index_path", side_effect=index_path),
                mock.patch.object(rc, "check_packets", side_effect=rc.CampaignAbort("past index gate")) as packets,
                mock.patch.object(rc.engine, "problem", return_value={"source": "A", "version_info": []}),
                mock.patch.object(rc, "execute") as execute,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err),
            ):
                code = rc.cli_execute(
                    rc.CampaignOptions(agent_dir=Path("/tmp"), prefix="zz-offline-test", rows="A,B", profile="openrouter", replicates=1, all_toolchains=False)
                )
            self.assertFalse((runs / "zz-offline-test-campaign").exists())
            execute.assert_not_called()
        return code, err.getvalue(), packets

    def test_missing_measure_index_aborts_and_names_rows(self):
        code, err, packets = self._main_with_index(lambda name: None if name == "B" else Path("/idx") / name)
        self.assertEqual(code, 1)
        self.assertIn("aborted before any paid run", err)
        self.assertIn("uv run arena index build B", err)
        self.assertNotIn("index build A", err)
        packets.assert_not_called()

    def test_present_index_proceeds_past_gate(self):
        code, err, packets = self._main_with_index(lambda name: Path("/idx") / name)
        self.assertEqual(code, 1)
        self.assertIn("past index gate", err)
        packets.assert_called_once()


class ExecuteAndReportTests(unittest.TestCase):
    def test_execute_runs_one_subprocess_with_limit_and_reads_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = rc.plan("p", ["A"], "openrouter", 1)[0]
            directory = write_run(root, spec["run_id"], True)
            (directory / "run-config.json").write_text(json.dumps({"packet_sha256": "h"}))
            seen = []
            fake = lambda cmd, **kw: seen.append(cmd) or SimpleNamespace(returncode=0)  # noqa: E731
            with mock.patch.object(rc, "RUNS", root):
                row = rc.execute(
                    spec, 0.1, "high", [], root, "h", run_fn=fake, result_fn=lambda d: fixture_summary(70.0)
                )
            self.assertEqual(len(seen), 1)
            self.assertIn("--limit-usd", seen[0])
            self.assertIn("0.1", seen[0])
            self.assertIn("--limit-usd", seen[0])
            self.assertTrue(row["packet_matches"])
            self.assertTrue(row["helpers"]["best_uses_helper"])

    def test_sequential_execution_order(self):
        order = []
        specs = rc.plan("p", ["A", "B"], "openrouter", 2)
        fake = lambda cmd, **kw: order.append(cmd[cmd.index("--run-id") + 1]) or SimpleNamespace(returncode=0)  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp:
            for spec in specs:
                rc.execute(spec, 0.1, "high", [], Path(tmp), "h", run_fn=fake, result_fn=lambda d: None)
        self.assertEqual(order, [s["run_id"] for s in specs])

    def test_aggregation_over_replicates(self):
        specs = rc.plan("p", ["A"], "openrouter", 3)
        proxies = [60.0, 80.0, None]
        runs = [
            rc.run_row(
                s,
                fixture_summary(p, spent=0.05 * (i + 1), stop="finished" if i else "cap"),
                0,
                "h",
                "h",
            )
            for i, (s, p) in enumerate(zip(specs, proxies, strict=False))
        ]
        report = rc.aggregate(runs, {"A": "h"})
        group = report["groups"][0]
        self.assertEqual(group["best_proxy"], {"min": 60.0, "median": 70.0, "max": 80.0})
        self.assertEqual((group["replicates"], group["verified_runs"]), (3, 2))
        self.assertEqual(group["stop_reasons"], {"cap": 1, "finished": 2})
        self.assertAlmostEqual(group["spent_usd"]["total"], 0.05 * 6)
        self.assertTrue(report["identical_packets"])
        text = rc.render(report)
        self.assertIn("min/median/max: 60/70/80", text)
        self.assertIn("stop reasons", text)
        bad = rc.aggregate([rc.run_row(specs[0], fixture_summary(1.0), 0, "x", "h")], {"A": "h"})
        self.assertFalse(bad["identical_packets"])

    def test_helper_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            with_helper = write_run(Path(tmp), "a", True)
            plain = write_run(Path(tmp), "b", False)
            self.assertEqual(
                rc.helper_discovery(with_helper, "#2"), {"candidates_with_helpers": 1, "best_uses_helper": True}
            )
            self.assertEqual(
                rc.helper_discovery(plain, "#2"), {"candidates_with_helpers": 0, "best_uses_helper": False}
            )


# Plain (non-TTY) output captured before the live campaign view existed; it must stay byte-identical.
PLAIN_DRY_RUN = (
    "profile openrouter: orchestrator gpt-6.1-sol-or, worker deepseek-v4.1-flash-or\n"
    "6 runs (2 rows x 3 replicates, profile openrouter, 1 lane(s) at a time); limit $0.1 each; planned spend $0.60\n"
    "lanes:\n"
    "  default -> /tmp\n"
    "lane default:\n"
    "  arena run --profile openrouter --theorem A.b --run-id p-A.b-gpt-6.1-sol-or-r1 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
    "  arena run --profile openrouter --theorem A.b --run-id p-A.b-gpt-6.1-sol-or-r2 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
    "  arena run --profile openrouter --theorem A.b --run-id p-A.b-gpt-6.1-sol-or-r3 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
    "  arena run --profile openrouter --theorem C.d --run-id p-C.d-gpt-6.1-sol-or-r1 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
    "  arena run --profile openrouter --theorem C.d --run-id p-C.d-gpt-6.1-sol-or-r2 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
    "  arena run --profile openrouter --theorem C.d --run-id p-C.d-gpt-6.1-sol-or-r3 --limit-usd 0.1 --thinking high --agent-dir /tmp\n"
)
PLAIN_FAKE_RUN = (
    "packet 1/2 A: building (Lean context; cached rows are quick, new rows take minutes)\n"
    "packet 1/2 A: certified in 0s (1,234 chars)\n"
    "packet 2/2 B: building (Lean context; cached rows are quick, new rows take minutes)\n"
    "packet 2/2 B: certified in 0s (1,234 chars)\n"
    "12:00:00 start  fake-A-gpt-6.1-sol-or-r1 (row A)\n"
    "12:00:00 cleanup fake-A-gpt-6.1-sol-or-r1: reaped 0, MemAvailable 16.4 GB\n"
    "12:00:00 done   fake-A-gpt-6.1-sol-or-r1 (row A, exit 0): stop reason none, spend $0.0500\n"
    "12:00:00 start  fake-B-gpt-6.1-sol-or-r1 (row B)\n"
    "12:00:00 cleanup fake-B-gpt-6.1-sol-or-r1: reaped 0, MemAvailable 16.4 GB\n"
    "12:00:00 done   fake-B-gpt-6.1-sol-or-r1 (row B, exit 75): stop reason none, spend $0.0500\n"
    "12:00:00 skipped fake-B-gpt-6.1-sol-or-r1: Lean unhealthy, no model spend; continuing with the next row\n"
    "                   Campaign fake                    \n"
    "┏━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┓\n"
    "┃ Row ┃ Model          ┃ Runs ┃ Verified ┃ Spend   ┃\n"
    "┡━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━╇━━━━━━━━━┩\n"
    "│ A   │ gpt-6.1-sol-or │ 1    │ 0        │ $0.0500 │\n"
    "│ B   │ gpt-6.1-sol-or │ 1    │ 0        │ $0.0500 │\n"
    "└─────┴────────────────┴──────┴──────────┴─────────┘\n"
)

SLEEPER = """
import pathlib, signal, sys, time
result, ready = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])

def graceful(signum, frame):
    result.parent.mkdir(parents=True, exist_ok=True)
    result.write_text('{"stop_reason": "interrupted"}')  # what `arena run` writes on its first SIGINT
    time.sleep(0.2)
    sys.exit(130)

signal.signal(signal.SIGINT, graceful)
ready.write_text("ready")
time.sleep(20)
sys.exit(0)
"""


class FakeSampler:
    def start(self):
        pass

    def run_started(self):
        pass

    def run_finished(self):
        pass

    def stop(self):
        return {"samples": 1}


def campaign_args(prefix: str) -> SimpleNamespace:
    return SimpleNamespace(
        prefix=prefix,
        profile="openrouter",
        replicates=1,
        jobs=1,
        limit_usd=0.1,
        thinking="high",
        min_free_gb=8.0,
        cleanup_wait=1.0,
        prewarm_minutes=0,
        json=False,
        plain=False,
    )


@contextlib.contextmanager
def offline_campaign(root: Path, packets=None):
    """Everything `_run_campaign` touches besides the runs themselves, faked: no Lean, Pi or provider."""
    housekeeping = functools.partial(
        rc.Housekeeping, mem_fn=lambda: 16.4, service_gb_fn=lambda: 0.0, sweep_fn=lambda *a: 0
    )
    with (
        mock.patch.object(rc, "RUNS", root),
        mock.patch.object(rc, "check_indexes"),
        mock.patch("arena.campaign.packet", side_effect=packets or (lambda row, model=None, worker=None: "x" * 1234)),
        mock.patch.object(rc, "Housekeeping", housekeeping),
        mock.patch.object(rc.scheduler, "ResourceSampler", FakeSampler),
        mock.patch.object(rc.scheduler, "mem_total_default", return_value=16.0),
        mock.patch.object(
            rc.engine, "problem", side_effect=lambda name: {"name": name, "source": name, "version_info": []}
        ),
        mock.patch.object(rc.scheduler, "row_projects", return_value=[]),
        mock.patch.object(rc.lean_session, "ensure_service", return_value="/fake/socket"),
        mock.patch.object(rc.lean_session, "request", return_value={"ok": True}),
        mock.patch("arena.result.read_result", return_value={"spent_usd": 0.05}),
        mock.patch.dict(os.environ),
    ):
        yield


LOCK = {"pid": 42, "prefix": "fake", "started": "2026-10-13T00:00:00+00:00", "argv": []}


class PlainOutputTests(unittest.TestCase):
    def test_dry_run_plain_output_is_byte_identical(self):
        out = io.StringIO()
        with (
            mock.patch.object(
                rc.engine, "problem", side_effect=lambda name: {"name": name, "source": name, "version_info": []}
            ),
            contextlib.redirect_stdout(out),
        ):
            code = rc.cli_execute(
                rc.CampaignOptions(
                    agent_dir=Path("/tmp"),
                    prefix="p", rows="A.b,C.d", profile="openrouter", limit_usd=0.1, replicates=3, cards=False, code_mode="off", all_toolchains=False, dry_run=True, show_commands=True
                )
            )
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue(), PLAIN_DRY_RUN)

    def test_fake_run_plain_output_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            specs = rc.plan("fake", ["A", "B"], "openrouter", 1)
            codes = {specs[0]["run_id"]: 0, specs[1]["run_id"]: 75}

            def fake_run(cmd, **_kw):
                run_id = cmd[cmd.index("--run-id") + 1]
                (root / run_id).mkdir()
                (root / run_id / "run-config.json").write_text(json.dumps({"packet_sha256": "hash"}))
                return SimpleNamespace(returncode=codes[run_id])

            out = io.StringIO()
            with (
                offline_campaign(root),
                mock.patch("time.strftime", return_value="12:00:00"),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                code = rc._run_campaign(
                    campaign_args("fake"), ["A", "B"], ["gpt-6.1-sol-or"], specs, [], LOCK, run_fn=fake_run
                )
        self.assertEqual(code, 1)  # the fake packets do not match the runs' recorded hash
        self.assertEqual(out.getvalue(), PLAIN_FAKE_RUN)


class OperatorStopTests(unittest.TestCase):
    def test_first_ctrl_c_stops_launching_and_lets_the_running_run_finish_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            specs = rc.plan("fake", ["A", "B"], "openrouter", 1)
            ready = root / "ready"
            launched, controls = [], []

            def sleeper(cmd, stop=None, **kw):
                run_id = cmd[cmd.index("--run-id") + 1]
                launched.append(run_id)
                controls.append(stop)
                result = root / run_id / "result.json"
                return rc.run_child([sys.executable, "-c", SLEEPER, str(result), str(ready)], stop=stop, **kw)

            def operator():  # Ctrl+C once the child is up and handling SIGINT
                deadline = time.monotonic() + 10
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                os.kill(os.getpid(), signal.SIGINT)

            raw = io.StringIO()
            thread = threading.Thread(target=operator)
            started = time.monotonic()
            with offline_campaign(root), contextlib.redirect_stdout(raw):
                thread.start()
                code = rc._run_campaign(
                    campaign_args("fake"), ["A", "B"], ["gpt-6.1-sol-or"], specs, [], LOCK, run_fn=sleeper
                )
            thread.join()
            self.assertLess(time.monotonic() - started, 5)
            self.assertEqual(code, 130)
            self.assertEqual(launched, [specs[0]["run_id"]])  # nothing launched after the stop
            self.assertTrue((root / specs[0]["run_id"] / "result.json").exists())  # the child stopped gracefully
            self.assertFalse(controls[0].running())
            report = json.loads((root / "fake-campaign" / "campaign.json").read_text())
            self.assertEqual([run["exit_code"] for run in report["runs"]], [130])
            text = raw.getvalue()
            self.assertIn("stop requested", text)
            self.assertIn("stopped by operator: 1 run(s) stopped, 1 never launched", text)
            self.assertIn("stopped fake-A", text)
            self.assertIn("result.json", text)
            self.assertNotIn("Traceback", text)
            self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def test_second_ctrl_c_forces_and_third_kills_the_run_process_group(self):
        sent, killed = [], []
        child = mock.Mock(pid=4242)
        child.poll.return_value = None
        child.send_signal.side_effect = sent.append
        stop = rc.StopControl(rc.Progress(), kill_fn=lambda pgid, number: killed.append((pgid, number)))
        stop.track(child)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            stop.handle()
            self.assertTrue(stop.requested)
            stop.handle()
            stop.handle()
        self.assertEqual(sent, [signal.SIGINT, signal.SIGINT])  # `arena run`: first = clean stop, second = kill Pi
        self.assertEqual(killed, [(4242, signal.SIGKILL)])
        self.assertIn("Ctrl+C again to force", out.getvalue())

    def test_ctrl_c_during_the_checks_exits_130_before_any_run(self):
        def interrupted(_row):
            raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            specs = rc.plan("fake", ["A"], "openrouter", 1)
            errors = io.StringIO()
            with (
                offline_campaign(root, packets=interrupted),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(errors),
            ):
                code = rc._run_campaign(campaign_args("fake"), ["A"], ["gpt-6.1-sol-or"], specs, [], LOCK)
            self.assertEqual(code, 130)
            self.assertFalse((root / "fake-campaign").exists())
            self.assertIn("interrupted before any paid run", errors.getvalue())


class CampaignRunOptionsTests(unittest.TestCase):
    def test_run_options_are_campaign_options_and_double_dash_is_refused(self):
        from cyclopts.exceptions import CycloptsError

        from arena.cli import app

        def plan(*extra):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = app(["campaign", "--agent-dir", "/tmp", "--dry-run", "--show-commands", "--plain", "--prefix", "t06", "--rows", "Core.InitsUpdatesComm",
                            "--profile", "subscription", "--replicates", "1", "--limit-usd", "2.5", *extra],
                           exit_on_error=False, print_error=False)
            return code, out.getvalue()

        code, out = plan()
        self.assertEqual(code, 0)
        self.assertIn("1 rows x 1 replicates, profile subscription", out)
        self.assertIn("--thinking", out)
        self.assertIn("--cards --code-mode sol --all-toolchains", out)  # the submission defaults
        off = plan("--no-cards", "--code-mode", "off", "--no-all-toolchains")[1]
        for flag in ("--cards", "--code-mode", "--all-toolchains"):
            self.assertNotIn(flag, off)
        with self.assertRaises(CycloptsError):
            plan("--", "--cards")


if __name__ == "__main__":
    unittest.main()


class StdlibSourceTest(unittest.TestCase):
    def test_reads_lean_library_alias_from_toolchain(self):
        from arena import campaign as c

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / ".elan/toolchains/leanprover--lean4---v4.29.1/src/lean/Init/Data/X.lean"
            target.parent.mkdir(parents=True)
            target.write_text("theorem x : True := trivial\n")
            with mock.patch.object(Path, "home", return_value=Path(tmp)):
                self.assertIn("theorem x", c._stdlib_source("v4.29.1", ".lean-stdlib/lean/Init/Data/X.lean"))
                with self.assertRaises(ValueError):
                    c._stdlib_source("v4.29.1", ".lean-stdlib/lean/../secret.lean")
                with self.assertRaises(ValueError):
                    c._stdlib_source("v4.29.1", ".lean-stdlib/lean/Init/Missing.lean")


class LeanUnhealthyTests(unittest.TestCase):
    def test_campaign_continues_after_a_lean_unhealthy_row_and_reports_it(self):
        specs = rc.plan("p", ["A", "B"], "openrouter", 1)
        codes = {specs[0]["run_id"]: 75, specs[1]["run_id"]: 0}
        ran = []

        def fake(cmd, **kw):
            run_id = cmd[cmd.index("--run-id") + 1]
            ran.append(run_id)
            return SimpleNamespace(returncode=codes[run_id])

        def summary(directory):
            return (
                fixture_summary(None, spent=0.0, stop="lean_unhealthy")
                if directory.name == specs[0]["run_id"]
                else fixture_summary(70.0)
            )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for spec in specs:
                write_run(root, spec["run_id"], False)
            out = io.StringIO()
            with mock.patch.object(rc, "RUNS", root), contextlib.redirect_stdout(out):
                runs = [rc.execute(spec, 0.1, "high", [], root, "h", run_fn=fake, result_fn=summary) for spec in specs]
        self.assertEqual(ran, [s["run_id"] for s in specs])
        self.assertIn("skipped", out.getvalue())
        self.assertEqual([r["exit_code"] for r in runs], [75, 0])
        self.assertEqual([r["run_id"] for r in rc.lean_unhealthy_rows(runs)], [specs[0]["run_id"]])
        text = rc.render(rc.aggregate(runs, {"A": "h", "B": "h"}))
        self.assertIn("LEAN UNHEALTHY: 1 run(s)", text)
        self.assertIn(specs[0]["run_id"], text)

    def test_execute_cleans_up_around_each_run(self):
        spec = rc.plan("p", ["A"], "openrouter", 1)[0]
        calls = []
        hk = mock.Mock()
        hk.before_run.side_effect = lambda run_id: calls.append(("before", run_id))
        hk.after_run.side_effect = lambda run_id, directory: calls.append(("after", run_id))
        fake = lambda cmd, **kw: calls.append(("run",)) or SimpleNamespace(returncode=1)  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rc, "RUNS", Path(tmp)):
            rc.execute(spec, 0.1, "high", [], Path(tmp), "h", run_fn=fake, result_fn=lambda d: None, housekeeping=hk)
        self.assertEqual(calls, [("before", spec["run_id"]), ("run",), ("after", spec["run_id"])])

    def test_provider_unreachable_runs_are_listed_for_rerun(self):
        spec = rc.plan("p", ["A"], "openrouter", 1)[0]
        row = rc.run_row(spec, fixture_summary(None, spent=0.03, stop="provider_unreachable"), 1, "h", "h")
        self.assertEqual(rc.provider_unreachable_rows([row]), [row])
        text = rc.render(rc.aggregate([row], {"A": "h"}))
        self.assertIn(f"PROVIDER UNREACHABLE (rerun): 1 run(s): {row['run_id']} ($0.0300)", text)


class RepeatedTextTests(unittest.TestCase):
    def test_body_repeats_are_listed_with_savings_and_the_statement_is_skipped(self):
        from arena.campaign import repeated_text

        span = "(hA.of_le (right_eq_inf.mp rfl))"
        proof = f"theorem t (h : {span}) : True := by\n  exact f {span}\n  exact g {span} x\n  exact k {span}\n  simp {span}\n"
        items = repeated_text(proof, 0.5)
        self.assertEqual([(item["text"], item["count"]) for item in items], [(span, 4)])
        self.assertEqual((items[0]["tokens"], items[0]["saved_tokens"]), (7, 3 * 7 - 11))
        self.assertEqual(items[0]["points"], round(items[0]["saved_tokens"] * 0.5, 2))
        self.assertEqual(repeated_text("theorem t : True := by\n  simp\n  rfl\n", 0.5), [])


class SlugTests(unittest.TestCase):
    def test_long_names_sharing_a_prefix_get_distinct_run_ids(self):
        a = rc.slug("FTheory.SU5.ChargeSpectrum.isPhenoClosedQ5_viableCharges")
        b = rc.slug("FTheory.SU5.ChargeSpectrum.isPhenoClosedQ10_viableCharges")
        self.assertNotEqual(a, b)
        self.assertLessEqual(len(a), 40)
        self.assertEqual(rc.slug("putnam_1964_a4"), "putnam_1964_a4")
