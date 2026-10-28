"""The `idea` field: an id or a new label on compile, scratch and a delegate message lands on the ledger rows."""

import unittest
from pathlib import Path
from unittest.mock import patch

from arena import campaign, orchestration, tools
from tests import test_orchestration
from tests.test_orchestration import _run_dir, _seed_parent
from tests.test_tools_compile import CascadeCase


def _rows(directory, kind, **match):
    return [e for e in campaign.events(directory) if e.get("kind") == kind
            and all(e.get(key) == value for key, value in match.items())]


class CompileIdeaTests(CascadeCase):
    def test_idea_reaches_candidate_and_probe_rows_unknown_ids_are_accepted(self):
        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  ring"], "idea": "I9"})
        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  bad"], "idea": "  two\nlines  "})
        self.assertEqual(len(_rows(self.directory, "candidate", idea="I9")), 1)
        self.assertEqual(len(_rows(self.directory, "probe", idea="two lines")), 1)

    def test_idea_is_kept_whole_and_a_splice_carries_it(self):
        tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  ring\n  exact foo"]})
        done = tools.compile_tool("T", "logic", {"steps": "s1", "text": "simp only", "idea": "x" * 200})
        self.assertTrue(done["ok"])
        self.assertEqual(len(_rows(self.directory, "candidate", idea="x" * 200)), 1)

    def test_omitted_idea_leaves_no_field_and_is_not_rejected(self):
        result = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  simp\n  ring"]})
        self.assertTrue(result["ok"])
        self.assertTrue(all("idea" not in e for e in campaign.events(self.directory)))

    def test_drafts_are_plain_strings_so_the_idea_is_call_level_only(self):
        result = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": [{"text": "by simp", "idea": "I1"}]})
        self.assertEqual(result["items"][0]["error"]["code"], "invalid_draft")


class ScratchIdeaTests(CascadeCase):
    def test_scratch_rows_and_promotion_carry_the_idea(self):
        parent = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})["items"][0]["node"]
        tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat", "idea": "I4"})
        scratch = [e for e in campaign.events(self.directory) if e.get("kind") == "scratch"]
        self.assertTrue(scratch and all(e.get("idea") == "I4" for e in scratch if e["phase"] in ("accepted", "outcome")))
        tools.scratch_tool("T", "logic", {"replacement": "trivial", "at": {"node": parent, "steps": [1, 1]},
                                          "idea": "new label"})
        accepted = [e for e in campaign.events(self.directory)
                    if e.get("kind") == "scratch" and e.get("phase") == "accepted" and e.get("idea") == "new label"]
        self.assertEqual(len(accepted), 1)
        self.assertTrue(_rows(self.directory, "candidate", idea="new label"))

    def test_scratch_without_idea_has_no_field(self):
        tools.scratch_tool("T", "logic", {"from": ["new"], "code": "#check Nat"})
        self.assertTrue(all("idea" not in e for e in campaign.events(self.directory)))


class DelegateIdeaTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(orchestration, "_worker_packet", return_value="WORKER PACKET")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_message_to_a_running_job_carries_the_idea_and_omitting_it_adds_none(self):
        with _run_dir() as tmp:
            directory = Path(tmp)
            _seed_parent(directory)
            started, _child = test_orchestration.SteerAndNoteTests._active_job(self, directory, "op-idea-start")
            for name, extra in (("op-idea-a", {"idea": "I2  moved\n"}), ("op-idea-b", {})):
                reply = orchestration.delegate(
                    directory, operation_id=name, run_id="run-1", actor_id="sol", session_id="sol-session",
                    task=f"task {name}", job_id=started["job_id"], open_child=lambda _launch: None, **extra)
                self.assertTrue(reply["ok"])
            rows = [r for r in orchestration._history(directory) if r.get("type") == "job_message"]
            self.assertEqual([r.get("idea") for r in rows], ["I2 moved", None])
