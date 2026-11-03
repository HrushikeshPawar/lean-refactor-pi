"""The graph viewer's payload, static snapshot and hub server."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arena_dashboard.graph import build_snapshot
from arena_dashboard.graph_state import graph_state
from arena_dashboard.serve import graph_payload

from arena import campaign
from tests.graph_support import FakeRunCase


class GraphStateTests(FakeRunCase):
    def test_a_draft_is_filed_from_its_named_parent_and_a_failed_compile_still_has_node(self):
        reference = campaign._proof_ids(campaign.events(self.directory))[0]
        operation = {"type": "edited_from", "from": [reference]}
        result = self.evaluate("theorem t := by\n  ref2", operation=operation)
        graph = graph_state("logic")
        edge = graph["nodes"][-1]["edge"]
        self.assertEqual(edge["type"], "edited_from")
        self.assertEqual(edge["from"], [reference])
        self.assertEqual(result["candidate"], "#2")

        failed = self.evaluate("theorem t := by\n  bad", operation=operation)
        graph = graph_state("logic")
        self.assertEqual(graph["nodes"][-1]["edge"]["type"], "edited_from")
        self.assertEqual(failed["candidate"], "#3")


class ViewerTests(unittest.TestCase):
    def test_static_snapshot_and_live_payload(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(campaign, "RUNS_ROOT", Path(temporary) / "runs"):
            directory = campaign.run_dir("viewer")
            campaign._append(directory, {"kind": "init", "theorem": "T"})
            with (
                patch(
                    "arena_dashboard.serve.graph_state",
                    return_value={
                        "run_id": "viewer",
                        "theorem": "T",
                        "nodes": [],
                        "evaluations": 0,
                        "ledger_events": 1,
                        "merge_checks": [],
                        "milestones": [],
                        "frontier": [],
                        "timeline": [],
                    },
                ),
                patch("arena_dashboard.serve.run_dir", return_value=directory),
            ):
                output = build_snapshot("viewer", Path(temporary) / "snapshot.html")
                self.assertIn("window.GRAPH_SNAPSHOT", output.read_text())
                self.assertEqual(graph_payload("viewer")["run_id"], "viewer")

    def test_spend_chart_has_one_point_per_settled_request_split_by_component(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "cost-ledger.jsonl").write_text(
                '{"kind":"settle","id":"one","usd":0.1,"pi_embedded_cost_usd":0.1,"ts":1791274568395,'
                '"tokens":{"input":1,"output":10,"cache_read":0,"cache_write":50},'
                '"ledger_components_usd":{"input":0.01,"output":0.04,"cacheRead":0,"cacheWrite":0.05}}\n'
                '{"kind":"settle","id":"two","usd":0.2,"pi_embedded_cost_usd":0.2,'
                '"tokens":{"input":1,"output":20,"cache_read":150,"cache_write":50},'
                '"ledger_components_usd":{"input":0.01,"output":0.09,"cacheRead":0.08,"cacheWrite":0.02}}\n'
            )
            (directory / "run-config.json").write_text('{"limit_usd": 0.1}')
            with (
                patch("arena_dashboard.serve.graph_state", return_value={}),
                patch("arena_dashboard.serve.run_dir", return_value=directory),
            ):
                payload = graph_payload("viewer")
            timeline = payload["cost_timeline"]
            self.assertEqual([row["number"] for row in timeline], [1, 2])
            self.assertEqual([round(row["spent_usd"], 3) for row in timeline], [0.1, 0.3])
            self.assertEqual(
                {k: round(v, 3) for k, v in timeline[-1]["parts"].items()},
                {"input": 0.02, "output": 0.13, "cache_read": 0.08, "cache_write": 0.07},
            )
            self.assertAlmostEqual(timeline[1]["reuse_pct"], 100 * 150 / 201)  # read / (input + read + write)
            self.assertAlmostEqual(timeline[0]["ts"], 1791274568.395)
            self.assertAlmostEqual(payload["cost"]["pi_embedded_usd"], 0.3)
            self.assertEqual(payload["limit_usd"], 0.1)

    def test_score_charts_start_from_the_original_proof(self):
        from arena_dashboard.serve import baseline_point

        payload = {
            "theorem": "Core.InitsUpdatesComm",
            "nodes": [{"id": "ref", "origin": "reference"}, {"id": "a", "origin": "model"}],
        }
        point = baseline_point(payload)
        assert point is not None
        self.assertEqual(
            (point["number"], point["proof_id"], point["tokens"], point["local_proxy"]), (0, "ref", 224, 33.33)
        )
        assert isinstance(point["heartbeat"], (int, float))
        self.assertGreater(point["heartbeat"], 0)
        self.assertIsNone(baseline_point({"theorem": "Core.InitsUpdatesComm", "nodes": []}))

    def test_original_proof_node_shows_its_published_numbers(self):
        from arena_dashboard.serve import baseline_point, give_reference_its_numbers

        payload = {
            "theorem": "Core.InitsUpdatesComm",
            "nodes": [
                {
                    "id": "ref",
                    "origin": "reference",
                    "status": "unevaluated",
                    "tokens": None,
                    "heartbeat": None,
                    "local_proxy": None,
                },
                {"id": "a", "origin": "model", "tokens": None},
            ],
        }
        payload["baseline"] = baseline_point(payload)
        give_reference_its_numbers(payload)
        ref, other = payload["nodes"]
        self.assertEqual((ref["status"], ref["tokens"], ref["local_proxy"]), ("full", 224, 33.33))
        assert isinstance(ref["heartbeat"], (int, float))
        self.assertGreater(ref["heartbeat"], 0)
        self.assertIsNone(other["tokens"])

    def test_hub_lists_matching_runs_and_serves_each_viewer_under_its_own_path(self):
        import threading
        import urllib.error
        import urllib.request
        from http.server import ThreadingHTTPServer

        from arena_dashboard.serve import Runs, handler_for

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name, model in (
                ("rep-r3-model-a", "deepseek-v4.1-flash"),
                ("rep-r3-model-b", "deepseek-v4.1-flash"),
                ("rep-r3-matrix", None),
                ("other-run", "deepseek-v4.1-flash"),
            ):
                (root / name).mkdir()
                if model:
                    (root / name / "ledger.jsonl").write_text('{"kind":"init","theorem":"T"}\n')
                    (root / name / "run-config.json").write_text(
                        json.dumps({"model": model, "limit_usd": 0.1, "theorem": "Core.InitsUpdatesComm"})
                    )
            (root / "rep-r3-model-b" / "summary.json").write_text('{"stop_reason": "actual_usage_cap"}')
            (root / "rep-r3-model-b" / "cost-ledger.jsonl").write_text(
                '{"kind":"settle","usd":0.03}\n{"kind":"settle","usd":0.02}\n'
            )
            with (
                patch("arena_dashboard.serve.run_dir", side_effect=lambda run_id: root / run_id),
                patch("arena_dashboard.serve.graph_state", side_effect=lambda run_id: {"run_id": run_id}),
                patch(
                    "arena_dashboard.viewer_data._run_state",
                    side_effect=lambda run_id, directory: {"best": {"candidate": "#5", "proxy": 81.76}}
                    if run_id == "rep-r3-model-b"
                    else {},
                ),
            ):
                server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(Runs([], "rep-r3-*")))
                threading.Thread(target=server.serve_forever, daemon=True).start()
                self.addCleanup(server.shutdown)
                base = f"http://127.0.0.1:{server.server_port}"

                def get(path):
                    with urllib.request.urlopen(base + path) as response:
                        return response.read().decode(), response.headers

                hub, headers = get("/")
                self.assertIn('src="hub.js"', hub)
                self.assertIn("frame-src 'self'", headers["Content-Security-Policy"])
                cards = json.loads(get("/runs.json")[0])
                # The matrix log directory has no ledger and runs outside the glob are not shown.
                self.assertEqual([c["run_id"] for c in cards], ["rep-r3-model-a", "rep-r3-model-b"])
                done = cards[1]
                self.assertEqual(
                    (done["finished"], done["best"]["proxy"], done["spent_usd"], done["requests"]),
                    (True, 81.76, 0.05, 2),
                )
                self.assertFalse(cards[0]["finished"])
                # The hub shows every change against the theorem's original proof.
                self.assertEqual(cards[0]["reference"], {"tokens": 224, "heartbeats": 4021, "proxy": 33.33})
                viewer, _ = get("/run/rep-r3-model-a/")
                self.assertIn('src="app.js"', viewer)
                self.assertEqual(json.loads(get("/run/rep-r3-model-a/graph.json")[0])["run_id"], "rep-r3-model-a")
                for bad in ("/run/other-run/", "/run/../secrets/", "/run/rep-r3-model-a/../../x"):
                    with self.assertRaises(urllib.error.HTTPError, msg=bad):
                        get(bad)
                # A run started after the server is found on the next request.
                (root / "rep-r3-model-c").mkdir()
                (root / "rep-r3-model-c" / "ledger.jsonl").write_text("")
                self.assertEqual(len(json.loads(get("/runs.json")[0])), 3)

    def test_a_single_run_still_gets_the_plain_viewer_at_the_root(self):
        from arena_dashboard.serve import Runs

        self.assertFalse(Runs(["one"]).hub)
        self.assertTrue(Runs(["one", "two"]).hub)
        self.assertTrue(Runs([], "x-*").hub)

    def test_settles_without_known_usage_do_not_raise_spend(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "cost-ledger.jsonl").write_text(
                '{"kind":"settle","id":"failed","usd":0,"usage_known":false}\n'
                '{"kind":"settle","id":"legacy","usd":0.3,"usage_known":false}\n'
                '{"kind":"settle","id":"paid","usd":0.12,"usage_known":true}\n'
            )
            with (
                patch("arena_dashboard.serve.graph_state", return_value={}),
                patch("arena_dashboard.serve.run_dir", return_value=directory),
            ):
                payload = graph_payload("viewer")
            self.assertEqual(payload["cost"]["spent_usd"], 0.12)

    def test_legacy_session_exposes_embedded_cost_total(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            session = directory / "session"
            session.mkdir()
            (session / "old.jsonl").write_text(
                '{"type":"message","message":{"usage":{"totalTokens":10,"cost":{"total":0.02}}}}\n'
            )
            with (
                patch("arena_dashboard.serve.graph_state", return_value={}),
                patch("arena_dashboard.serve.run_dir", return_value=directory),
            ):
                estimate = graph_payload("viewer")["cost_report"]["pi_embedded_estimate"]
            self.assertEqual(estimate, {"usd": 0.02, "priced_entries": 1, "missing_entries": 0})
