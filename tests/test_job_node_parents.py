"""A worker job's bare draft is filed under its role's parent, never as a root; Sol's dissimilar draft stays a root."""

from unittest.mock import patch

from arena import campaign, orchestration, tools
from tests.test_tools_compile import CascadeCase

FAR = "by\n  simp\n  ring\n  omega\n  exact foo"


class JobParentTests(CascadeCase):
    def edge(self, node_ref):
        history = campaign.events(self.directory)
        proof_id = campaign.resolve_node_ref(history, node_ref)
        return next(e for e in history if e.get("kind") == "edge" and e["proof_id"] == proof_id)

    def node_id(self, node_ref):
        return campaign.resolve_node_ref(campaign.events(self.directory), node_ref)

    def as_job(self, scope, anchor, job_id="j1"):
        job = {"job_id": job_id, "scope": scope, "anchor": anchor}
        env = patch.dict("os.environ", {"ARENA_JOB_ID": job_id, "ARENA_ACTIVATION_ID": "a1"})
        jobs = patch("arena.orchestration.jobs", return_value={"jobs": [job]})
        return env, jobs

    def compile_as(self, scope, anchor, request, job_id="j1"):
        env, jobs = self.as_job(scope, anchor, job_id)
        with env, jobs:
            result = tools.compile_tool("T", "logic", request)
        self.assertTrue(result["ok"], result)
        return result["items"][0]["node"]

    def test_trim_draft_is_filed_under_the_run_best(self):
        self.compile_as("island", {"node": "n1"}, {"drafts": ["by\n  trivial\n  done"]}, "j0")
        best = orchestration.proof_nodes(self.directory)[self.node_id("n2")]
        with patch("arena.orchestration.run_best", return_value=best):
            node = self.compile_as("trim", {}, {"drafts": [FAR]})
        edge = self.edge(node)
        self.assertEqual((edge["type"], edge["from"]), ("filed_under_focus", [best.proof_id]))

    def test_island_draft_is_filed_under_its_anchor_then_its_own_newest_closed_node(self):
        anchor = {"node": "n1"}
        first = self.compile_as("island", anchor, {"drafts": [FAR]})
        self.assertEqual(self.edge(first)["from"], [self.node_id("n1")])
        second = self.compile_as("island", anchor, {"drafts": ["by\n  nlinarith\n  linarith\n  positivity"]})
        edge = self.edge(second)
        self.assertEqual((edge["type"], edge["from"]), ("filed_under_focus", [self.node_id(first)]))

    def test_merge_draft_is_made_from_all_its_input_nodes(self):
        one = self.compile_as("island", {"node": "n1"}, {"drafts": [FAR]}, "j0")
        two = self.compile_as("island", {"node": "n1"}, {"drafts": ["by\n  nlinarith\n  positivity\n  omega"]}, "j9")
        nodes = ["n1", one, two]
        node = self.compile_as("merge", {"node": "n1", "nodes": nodes}, {"drafts": ["by\n  aesop\n  decide\n  rfl"]})
        edge = self.edge(node)
        self.assertEqual(edge["type"], "merged_from")
        self.assertEqual(edge["from"], [self.node_id(ref) for ref in nodes])
        self.assertGreaterEqual(len(edge["from"]), 2)

    def test_an_explicit_base_wins_over_the_job_default(self):
        other = self.compile_as("island", {"node": "n1"}, {"drafts": [FAR]}, "j0")
        node = self.compile_as("island", {"node": "n1"}, {"drafts": ["by\n  simp\n  norm_num"], "base": other})
        edge = self.edge(node)
        self.assertEqual(edge["from"], [self.node_id(other)])
        self.assertNotEqual(edge["type"], "root")

    def test_an_explicit_from_wins_over_the_job_default(self):
        other = self.compile_as("island", {"node": "n1"}, {"drafts": [FAR]}, "j0")
        node = self.compile_as("island", {"node": "n1"}, {"drafts": ["by\n  nlinarith\n  linarith"], "from": other})
        self.assertEqual(self.edge(node)["from"], [self.node_id(other)])

    def test_sols_dissimilar_draft_is_still_a_root(self):
        result = tools.compile_tool("T", "logic", {"drafts": [FAR]})
        edge = self.edge(result["items"][0]["node"])
        self.assertEqual((edge["type"], edge["from"]), ("root", []))
