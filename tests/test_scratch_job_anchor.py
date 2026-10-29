"""A job anchored to a whole proof may scratch any saved step; a job anchored to a step stays on it."""

import os
from unittest.mock import patch

from arena import campaign, tools
from arena.orchestration import _resolve_anchor
from tests.test_tools_read_goal_search import ToolCase


class ScratchJobAnchorTests(ToolCase):
    def test_whole_proof_job_accepts_steps_and_step_job_stays_pinned(self):
        first = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})["items"][0]["node"]
        second = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  exact True.intro"]})["items"][0]["node"]
        whole = _resolve_anchor(campaign.run_dir("logic"), "proof", {"node": first})
        step = tools._scratch_anchor("logic", {"at": {"node": first, "steps": [1, 1]}})
        for frozen, asked, expected in (
            (whole, {"node": second, "steps": [1, 1]}, second),
            (step, {"node": second, "steps": [1, 1]}, "ambiguous_anchor"),
        ):
            with (
                patch.dict(os.environ, {"ARENA_JOB_ID": "j1", "ARENA_ACTIVATION_ID": "a1"}),
                patch("arena.orchestration.jobs", return_value={"jobs": [{"job_id": "j1", "anchor": frozen}]}),
            ):
                got = tools._scratch_anchor("logic", {"at": asked})
            self.assertEqual(got if isinstance(got, str) else got["node"], expected)

    def test_a_step_range_past_the_node_says_its_step_count_and_the_step_of_a_line(self):
        node = tools.compile_tool("T", "logic", {"from": ["new"], "drafts": ["by\n  sorry"]})["items"][0]["node"]
        hint = tools._steps_hint("logic", {"at": {"node": node, "steps": [9, 9]}})
        self.assertIn(f"{node} has 1 steps", hint[0])
        self.assertIn("not source lines", hint[0])
