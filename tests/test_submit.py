"""arena submit on fixture rows. The cold check is injected, so no test runs Lean."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from arena.cli import app
from arena.package import load_manifest
from arena.submit import SubmitError, build_submission
from arena.submit.gates import cold_check, gate
from arena.submit.select import load_runs, resolve_runs

STATEMENTS = {
    "A.one": "theorem one : 1 = 1",
    "B.two": "theorem two : 2 = 2",
    "C.three": "theorem three : 3 = 3",
}
VERSIONS = [("v1", "c" * 40)]
AXES = {"tokens": 1.0, "heartbeats": 2.0, "compat": 30.0}


class SubmitTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.runs = self.root / "runs"
        self.out = self.root / "submission"
        self.runs.mkdir()
        self.plan = {}
        self.versions = {name: list(VERSIONS) for name in STATEMENTS}
        self._write_manifest()

    def _write_manifest(self):
        rows = []
        for name, statement in STATEMENTS.items():
            rows.append(
                {
                    "name": name,
                    "statement": statement,
                    "source": "s",
                    "version_info": [{version: commit} for version, commit in self.versions[name]],
                }
            )
        self.manifest = self.root / "warmup.jsonl"
        self.manifest.write_text("\n".join(json.dumps(row) for row in rows) + "\n")

    def cold(self, name, proof):
        spec = self.plan.get(proof, {})
        passed = spec.get("passed")
        if passed is None:
            passed = {version: True for version, _commit in self.versions[name]}
        return {
            "passed": passed,
            "tokens": spec.get("tokens", 10),
            "heartbeats": spec.get("heartbeats", 5),
            "proxy": spec.get("proxy", 80.0),
            "axes": AXES,
            "error": spec.get("error"),
        }

    def add_run(
        self,
        run_id,
        theorem="A.one",
        proof=None,
        proxy=80.0,
        spend=(0.5,),
        origin="model",
        tokens=10,
        heartbeats=5,
        code=None,
        tool_call_id=None,
        journal=False,
        config=True,
        step_goals=None,
    ):
        statement = STATEMENTS[theorem]
        proof = statement + " := by\n  rfl\n" if proof is None else proof
        self.plan.setdefault(proof, {"proxy": proxy, "tokens": tokens, "heartbeats": heartbeats})
        directory = self.runs / run_id
        directory.mkdir(parents=True)
        proof_id = f"cand-{run_id}"
        versions = [list(pair) for pair in self.versions[theorem]]
        if config:
            payload = {
                "theorem": theorem,
                "model": "deepseek-v4.1-flash",
                "provider": "deepseek",
                "model_version": "2026-01",
            }
            if code is not None:
                payload["code"] = code
            (directory / "run-config.json").write_text(json.dumps(payload))
        candidate = {
            "kind": "candidate",
            "proof_id": proof_id,
            "origin": origin,
            "source_versions": versions,
            "evaluator_sha256": "e" * 64,
            "ts": 2,
        }
        if tool_call_id:
            candidate["tool_call_id"] = tool_call_id
            candidate["request_id"] = "req-1"
        ledger = [
            {"kind": "init", "theorem": theorem, "versions": versions, "ts": 1},
            candidate,
            {
                "kind": "evaluation",
                "proof_id": proof_id,
                "mode": "full",
                "ts": 3,
                "result": {
                    "tokens": tokens,
                    "heartbeat": heartbeats,
                    "local_proxy": proxy,
                    "compat": {version: {"passed": True} for version, _commit in self.versions[theorem]},
                    "metrics": {"proxy": proxy, "axes": {key: {"contribution": value} for key, value in AXES.items()}},
                },
            },
        ]
        if step_goals is not None:
            ledger.append({"kind": "step_goals", "proof_id": proof_id, "goals": step_goals})
        (directory / "ledger.jsonl").write_text("\n".join(json.dumps(row) for row in ledger) + "\n")
        proofs = directory / "proofs"
        proofs.mkdir()
        (proofs / f"{proof_id}.lean").write_text(proof)
        settles = []
        requests = []
        for index, usd in enumerate(spend):
            settle_id = "req-1" if index == 0 and tool_call_id else f"{run_id}-s{index}"
            settles.append({"kind": "settle", "id": settle_id, "usd": usd, "usage_known": True, "tokens": {"input": 1}})
            requests.append({"kind": "request", "id": settle_id, "model": "deepseek-v4.1-flash", "retry_of": None})
        (directory / "cost-ledger.jsonl").write_text("\n".join(json.dumps(row) for row in settles) + "\n")
        if journal or tool_call_id:
            rows = [
                {"kind": "request", "id": "req-1", "turn": 4, "model": "deepseek-v4.1-flash"},
                {"kind": "tool_call", "id": "req-1", "turn": 4, "tool_call_id": tool_call_id or "call", "ts": 4000},
            ]
            (directory / "trace-journal.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        elif requests:
            (directory / "trace-journal.jsonl").write_text("\n".join(json.dumps(row) for row in requests) + "\n")
        return proof_id, proof, directory

    def build(self, *run_ids, **kwargs):
        kwargs.setdefault("single_run", False)
        return build_submission(
            kwargs.pop("name", "pack"),
            list(run_ids),
            cold_check=self.cold,
            memory_reader=lambda: None,
            runs_root=self.runs,
            output_root=self.out,
            manifest_path=self.manifest,
            **kwargs,
        )

    def test_gate_failures_block_the_file(self):
        cases = {
            "changed": STATEMENTS["A.one"].replace("1 = 1", "1 = 2") + " := by\n  rfl\n",
            "sorry": STATEMENTS["A.one"] + " := by\n  sorry\n",
            "comment": STATEMENTS["A.one"] + " := by\n  rfl -- sorry\n",
        }
        self.versions["A.one"] = [("v1", "c" * 40), ("v2", "d" * 40)]
        self._write_manifest()
        cold_fail = STATEMENTS["A.one"] + " := by\n  rfl\n"
        for name, proof in cases.items():
            with self.subTest(case=name):
                self.add_run(name, proof=proof, proxy=80.0)
                result = self.build(name, name=name)
                self.assertEqual(result.code, 1)
                self.assertFalse((result.directory / "proofs.jsonl").exists())
                text = (result.directory / "blocked.json").read_text()
                self.assertIn("A.one", text)
                self.assertIn("sorry" if name != "changed" else "differs", text)
        self.plan[cold_fail] = {"proxy": 80.0, "passed": {"v1": True, "v2": False}}
        self.add_run("cold", proof=cold_fail, proxy=80.0)
        result = self.build("cold", name="cold")
        self.assertEqual(result.code, 1)
        self.assertFalse((result.directory / "proofs.jsonl").exists())
        self.assertIn("v2", (result.directory / "blocked.json").read_text())

    def test_selection_uses_the_settled_proxy_when_it_disagrees_with_the_record(self):
        high = STATEMENTS["A.one"] + " := by\n  rfl -- HIGH\n"
        low = STATEMENTS["A.one"] + " := by\n  rfl -- LOW\n"
        self.plan[high] = {"proxy": 50.0}
        self.plan[low] = {"proxy": 70.0}
        self.add_run("high", proof=high, proxy=90.0, tokens=4)
        self.add_run("low", proof=low, proxy=70.0, tokens=8)
        result = self.build("high", "low")
        self.assertEqual(result.code, 0)
        rows = [json.loads(line) for line in (result.directory / "proofs.jsonl").read_text().splitlines()]
        self.assertEqual(rows, [{"name": "A.one", "proof": low}])
        manifest = json.loads((result.directory / "manifest.json").read_text())
        self.assertEqual(manifest["rows"][0]["proxy"], 70.0)
        self.assertEqual(manifest["rows"][0]["run_id"], "low")

    def test_static_gate_failures_never_reach_the_cold_compile(self):
        forbidden = STATEMENTS["A.one"] + " := by\n  native_decide\n"
        good = STATEMENTS["A.one"] + " := by\n  rfl\n"
        self.plan[good] = {"proxy": 70.0}
        self.add_run("forbidden", proof=forbidden, proxy=95.0)
        self.add_run("good", proof=good, proxy=70.0)
        compiled = []

        def recording(name, proof):
            compiled.append(proof)
            return self.cold(name, proof)

        result = build_submission(
            "static",
            ["forbidden", "good"],
            max_cold=1,
            single_run=False,
            cold_check=recording,
            runs_root=self.runs,
            output_root=self.out,
            manifest_path=self.manifest,
        )
        self.assertEqual(result.code, 0)
        self.assertEqual(compiled, [good])
        rejected = json.loads((result.directory / "manifest.json").read_text())["rejected"]
        self.assertEqual([item["row"] for item in rejected], ["A.one"])
        self.assertTrue(any("native_decide" in reason for reason in rejected[0]["reasons"]))

    def test_a_blocked_rebuild_keeps_the_last_good_submission(self):
        good = STATEMENTS["A.one"] + " := by\n  rfl\n"
        self.add_run("good", proof=good, proxy=80.0)
        first = self.build("good", name="keep")
        self.assertEqual(first.code, 0)
        kept = {path.name: path.read_bytes() for path in first.directory.iterdir()}
        self.add_run("bad", proof=STATEMENTS["A.one"] + " := by\n  sorry\n", proxy=90.0)
        second = self.build("bad", name="keep", overwrite=True)
        self.assertEqual(second.code, 1)
        for name, body in kept.items():
            self.assertEqual((second.directory / name).read_bytes(), body, name)
        self.assertIn("sorry", (second.directory / "blocked.json").read_text())

    def test_provenance_sums_selected_and_discarded_calls_and_the_ceiling_blocks(self):
        winner, _proof, directory = self.add_run(
            "win",
            proxy=80.0,
            spend=(0.4, 0.1),
            tool_call_id="call-9",
            code={"commit": "abc123", "dirty": False},
        )
        session = directory / "session"
        session.mkdir()
        (session / "pi.jsonl").write_text(
            json.dumps({"type": "message", "message": {"role": "assistant", "usage": {"cost": {"total": 5.0}}}}) + "\n"
        )
        self.add_run("lose", proxy=10.0, spend=(0.25,))
        self.add_run("aside", proxy=10.0, spend=(1.5,))
        before = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())
        result = self.build("win", "lose")
        after = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file())
        self.assertEqual(before, after)
        self.assertEqual(result.code, 0)
        provenance = json.loads((result.directory / "provenance.json").read_text())
        row = provenance["problems"]["A.one"]
        self.assertEqual(row["graph_id"], "n1")
        self.assertEqual(row["label"], "#1")
        self.assertEqual(row["proof_id"], winner)
        self.assertEqual(row["code"]["commit"], "abc123")
        self.assertEqual(row["tool_call_id"], "call-9")
        self.assertEqual(row["request_id"], "req-1")
        self.assertEqual(row["turn"], 4)
        self.assertAlmostEqual(row["spend_usd"], 0.75)
        calls = {call["run_id"]: call for call in row["calls"]}
        self.assertAlmostEqual(calls["win"]["settled_usd"], 0.5)
        self.assertAlmostEqual(calls["win"]["total_usd"], 5.0)
        self.assertEqual(sorted(item["usd"] for item in calls["win"]["attempts"]), [0.1, 0.4])
        self.assertEqual(calls["lose"]["attempts"][0]["usd"], 0.25)
        self.assertTrue(calls["lose"]["discarded"])
        self.assertAlmostEqual(row["unlisted_runs"]["aside"], 1.5)
        manifest = json.loads((result.directory / "manifest.json").read_text())
        self.assertEqual(manifest["rows"][0]["graph_id"], "n1")
        self.assertEqual(manifest["rows"][0]["label"], "#1")
        self.add_run("named", proxy=80.0, spend=(2.0,))
        self.add_run("hidden", proxy=10.0, spend=(1.5,))
        quiet = self.build("named", name="quiet")
        self.assertEqual(quiet.code, 0)
        quiet_row = json.loads((quiet.directory / "provenance.json").read_text())["problems"]["A.one"]
        self.assertAlmostEqual(quiet_row["spend_usd"], 2.0)
        self.assertAlmostEqual(quiet_row["unlisted_runs"]["hidden"], 1.5)
        discovered = self.build("named", name="discovered", discover=True)
        self.assertEqual(discovered.code, 1)
        self.assertIn("5.7500", (discovered.directory / "blocked.json").read_text())
        self.assertIn("hidden", (discovered.directory / "blocked.json").read_text())
        self.assertFalse((discovered.directory / "proofs.jsonl").exists())
        self.add_run("left", proxy=80.0, spend=(2.0,))
        self.add_run("right", proxy=70.0, spend=(1.5,))
        over = self.build("left", "right", name="sum")
        self.assertEqual(over.code, 1)
        body = (over.directory / "blocked.json").read_text()
        self.assertIn("3.5000", body)
        self.assertIn("left", body)
        self.assertIn("right", body)
        self.assertFalse((over.directory / "proofs.jsonl").exists())

    def test_a_clean_fixture_writes_every_submission_file(self):
        proof_id, proof, directory = self.add_run("good", proxy=80.0, spend=(0.2,), code={"commit": "abc123"})
        before = {path.relative_to(directory).as_posix() for path in directory.rglob("*")}
        repo = self.root / "repo"
        repo.mkdir()
        (repo / "README.md").write_text("hi\n")
        import subprocess

        def git(*args):
            subprocess.run(
                ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                check=True,
                capture_output=True,
            )

        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "init")
        result = self.build("good", archive=True, commit="HEAD", repo=repo)
        self.assertEqual(result.code, 0)
        self.assertEqual({path.relative_to(directory).as_posix() for path in directory.rglob("*")}, before)
        written = sorted(path.name for path in result.directory.iterdir())
        self.assertEqual(
            written,
            [
                "MANIFEST.md",
                "REPRODUCE.md",
                "code.zip",
                "manifest.json",
                "proofs.jsonl",
                "provenance.json",
            ],
        )
        row = json.loads((result.directory / "proofs.jsonl").read_text())
        self.assertEqual(row, {"name": "A.one", "proof": proof})
        self.assertEqual(
            json.loads((result.directory / "provenance.json").read_text())["problems"]["A.one"]["proof_id"],
            proof_id,
        )
        self.assertIn("uv run arena submit --name pack --runs good", (result.directory / "REPRODUCE.md").read_text())

    def test_unknown_run_and_unknown_provenance_are_rejected(self):
        with self.assertRaises(SubmitError) as raised:
            self.build("missing-run")
        self.assertIn("missing-run", str(raised.exception))
        (self.runs / "aa").mkdir()
        (self.runs / "aa-extra").mkdir()
        (self.runs / "aa" / "run-config.json").write_text("{}")
        self.assertEqual(resolve_runs(["aa"], self.runs), ["aa"])
        self.assertEqual(resolve_runs(["aa-"], self.runs), ["aa-extra"])
        bare = self.runs / "bare"
        bare.mkdir()
        (self.runs / "aa-bare").mkdir()
        self.add_run("aa-kept", theorem="A.one", proxy=80.0)
        mixed = self.build("aa-", "bare", name="bare")
        self.assertEqual(mixed.code, 0)
        self.assertTrue((mixed.directory / "proofs.jsonl").is_file())
        provenance = json.loads((mixed.directory / "provenance.json").read_text())
        rejected = {item["run_id"]: item["reasons"] for item in provenance["rejected_runs"]}
        self.assertEqual(rejected["bare"], ["unknown provenance"])
        self.assertEqual(rejected["aa-bare"], ["unknown provenance"])
        self.assertNotIn("aa-kept", rejected)
        names = {json.loads(line)["name"] for line in (mixed.directory / "proofs.jsonl").read_text().splitlines()}
        self.assertIn("A.one", names)

    def test_cold_check_stops_after_the_cap(self):
        high = STATEMENTS["A.one"] + " := by\n  rfl -- HIGH\n"
        low = STATEMENTS["A.one"] + " := by\n  rfl -- LOW\n"
        self.plan[high] = {"proxy": 10.0}
        self.plan[low] = {"proxy": 70.0}
        self.add_run("high", proof=high, proxy=90.0)
        self.add_run("low", proof=low, proxy=70.0)
        result = self.build("high", "low", name="capped", max_cold=1)
        self.assertEqual(result.code, 1)
        self.assertIn("A.one", (result.directory / "blocked.json").read_text())
        self.assertFalse((result.directory / "proofs.jsonl").exists())

    def test_failed_best_falls_back_and_a_row_with_no_pass_is_skipped_not_fatal(self):
        self.versions["A.one"] = [("v1", "c" * 40), ("v2", "d" * 40)]
        self._write_manifest()
        best = STATEMENTS["A.one"] + " := by\n  rfl -- BEST\n"
        next_best = STATEMENTS["A.one"] + " := by\n  rfl -- NEXT\n"
        bad_b = STATEMENTS["B.two"] + " := by\n  rfl -- BAD\n"
        self.plan[best] = {"proxy": 90.0, "passed": {"v1": True, "v2": False}}
        self.plan[next_best] = {"proxy": 70.0}
        self.plan[bad_b] = {"proxy": 80.0, "passed": {"v1": False}}
        self.add_run("one", proof=best, proxy=90.0)
        self.add_run("two", proof=next_best, proxy=70.0)
        self.add_run("three", theorem="B.two", proof=bad_b, proxy=80.0)
        result = self.build("one", "two", "three", name="fallback")
        self.assertEqual(result.code, 0)
        self.assertEqual([row["name"] for row in result.rows], ["A.one"])
        self.assertEqual(result.rows[0]["proof"], next_best)
        self.assertEqual(result.skipped, ["B.two"])
        self.assertIn("B.two", json.loads((result.directory / "manifest.json").read_text())["skipped_rows"])

    def test_cold_check_waits_for_free_memory_and_skips_when_unknown(self):
        canned = {
            "compat": {"v1": {"passed": True}},
            "tokens": 3,
            "heartbeat": 4,
            "local_proxy": 1.5,
            "metrics": {"axes": {"tokens": {"contribution": 0.5}}},
        }
        sleeps = []
        with patch("arena.engine.evaluate", return_value=canned):
            unknown = cold_check("A.one", "proof", memory_reader=lambda: None, sleep=lambda _seconds: sleeps.append(1))
        self.assertEqual(sleeps, [])
        self.assertEqual(unknown["proxy"], 1.5)
        self.assertEqual(unknown["heartbeats"], 4)
        free = iter([1.0, 9.0])
        with patch("arena.engine.evaluate", return_value=canned):
            cold_check("A.one", "proof", memory_reader=lambda: next(free), sleep=lambda _seconds: sleeps.append(1))
        self.assertEqual(sleeps, [1])

    def test_cold_check_gives_up_when_memory_stays_low(self):
        sleeps = []

        def sleep(_seconds):
            sleeps.append(1)
            if len(sleeps) > 10:
                raise AssertionError("still waiting past the timeout")

        with patch("arena.engine.evaluate", side_effect=AssertionError("compiled under low memory")):
            result = cold_check("A.one", "proof", memory_reader=lambda: 1.0, sleep=sleep, memory_timeout=3)
        self.assertEqual(len(sleeps), 3)
        self.assertIn("free memory", result["error"])
        row = load_manifest(self.manifest)["A.one"]
        reasons = gate(row, STATEMENTS["A.one"] + " := by\n  rfl\n", {**result, "recorded_proxy": 80.0})
        self.assertTrue(any("free memory" in reason for reason in reasons))

    def test_an_oversized_proof_fails_the_official_filter_gate(self):
        row = load_manifest(self.manifest)["A.one"]
        proof = STATEMENTS["A.one"] + " := by\n  rfl\n-- " + "a" * (256 * 1024) + "\n"
        cold = {**self.cold("A.one", proof), "recorded_proxy": 80.0}
        self.assertIn("official filter: too large (> 256 KiB of UTF-8 source)", gate(row, proof, cold))

    def test_a_run_the_graph_reader_cannot_build_is_rejected_not_raised(self):
        self.add_run("good", proxy=80.0)
        _candidate, _proof, directory = self.add_run("old", proxy=90.0)
        rows = [json.loads(line) for line in (directory / "ledger.jsonl").read_text().splitlines()]
        rows[-1]["result"]["compat"]["v1"]["diagnostics"] = ["Foo.lean:1:2: error: unknown identifier"]
        (directory / "ledger.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        loaded, rejected = load_runs(["old", "good"], self.runs)
        self.assertEqual([item["run_id"] for item in rejected], ["old"])
        self.assertEqual([run.run_id for run in loaded if run.reason is None], ["good"])
        result = self.build("old", "good")
        self.assertEqual(result.code, 0)
        provenance = json.loads((result.directory / "provenance.json").read_text())
        self.assertEqual([item["run_id"] for item in provenance["rejected_runs"]], ["old"])
        self.assertEqual(provenance["problems"]["A.one"]["run_id"], "good")

    def test_help_lists_the_upload_checklist_and_a_bad_name_exits_2(self):
        output = io.StringIO()
        with patch("sys.stdout", output), patch("sys.stderr", output):
            status = app(["submit", "--help"])
        self.assertIn(status, (0, None))
        text = output.getvalue()
        self.assertIn("prepares files only", text.lower())
        self.assertIn("owner uploads", text.lower())
        self.assertIn("code.zip", text)
        self.assertIn("November 8, 2026", text)
        self.assertIn("Submit", text)
        self.assertNotIn("--hybrids", text)
        self.assertNotIn("--previous", text)
        with patch("sys.stderr", io.StringIO()):
            code = app(["submit", "--name", "bad name", "--runs", "x"])
        self.assertEqual(code, 2)


class DiscoverTests(unittest.TestCase):
    def test_discover_runs_takes_prefixed_runs_with_a_config_only(self):
        from arena.submit.select import SubmitError, discover_runs

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, config in (("final-A-r1", True), ("final-A-r2", True), ("final-campaign", False), ("other-A-r1", True)):
                (root / name).mkdir()
                if config:
                    (root / name / "run-config.json").write_text("{}")
            self.assertEqual(discover_runs("final", root), ["final-A-r1", "final-A-r2"])
            with self.assertRaises(SubmitError):
                discover_runs("none", root)


if __name__ == "__main__":
    unittest.main()
