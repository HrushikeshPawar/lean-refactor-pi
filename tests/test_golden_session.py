"""Golden session: one realistic multi-turn run through every v7 tool form, on the Lean session path.

The first real v7 run broke on what no test drove: session-checked compiles from turn 3 onward
(every one returned internal_error) and a background full check that was never kicked.
"""

import json
import os
import re
import shutil
import unittest

from tests.pi_support import PI_AVAILABLE, FakeRun, message_text, same_usd
from tests.slow import slow
from tests.test_runner import FIXTURE, SPEND_90_PCT, START_TOOLS, STOP_TEXT, cheap_tool, offered_tools

# The fixture's update_none branch, closed two ways; the second is the text the sketch's hole is filled with.
NONE_CASE = "exact Exists.intro σ'' ⟨InitStatesUpdated Hinit, Hinit, UpdateStates.update_none⟩"
FILLED = "exact ⟨σ'', InitStatesUpdated Hinit, Hinit, UpdateStates.update_none⟩"

# Ids a node name must never take in delivered text: stored proof hashes, candidate labels, probe labels.
LEAKED_ID = re.compile(r"\b[0-9a-f]{64}\b|#\d|\bp\d+\b")
PYTHON_NONE = re.compile(r"\bNone\b")
# Model thinking time before the finish call; the same window the runner's background-check test gives.
FINISH_THINKING_MS = 150_000


def script() -> tuple[list[tuple[str, dict, str | None]], int]:
    """(tool, arguments, node the call must file) per turn, and the index of the turn that spends into the final tenth."""
    fixture = FIXTURE.read_text()
    variant = fixture.replace("intros Hup Hinit", "intro Hup Hinit")
    broken = fixture.replace("InitStatesUpdated Hinit", "InitStatesUpdatedNoSuchLemma Hinit")
    sketch = fixture.replace(NONE_CASE, "sorry")
    tokens_only = fixture.replace("intros Hup Hinit", "intro Hup\n  intro Hinit")
    assert len({fixture, variant, broken, sketch, tokens_only}) == 5
    turns: list[tuple[str, dict, str | None]] = [
        ("read", {"view": "map"}, None),
        ("read", {"node": "n1", "view": "source"}, None),
        ("search", {"queries": ["InitStatesUpdated", "UpdateStates"], "kind": "name"}, None),
        ("compile", {"from": ["new"], "drafts": [fixture], "check": "lean"}, "n2"),
        ("compile", {"base": "n2", "drafts": [variant], "check": "lean"}, "n3"),
        ("compile", {"splice": {"base": "n2", "steps": "s1", "text": "rintro Hup Hinit"}}, "n4"),
        ("compile", {"from": ["new"], "drafts": [sketch]}, "n5"),
        ("compile", {"fill": {"hole": "n5.h1", "text": FILLED}}, "n6"),
        ("compile", {"merge": {"base": "n6", "take": [{"from": "n4", "step": "s1"}]}}, "n7"),
        # Last filing compile: the background salvage of a broken draft files its own node whenever it finishes,
        # so a broken draft earlier would make every later node number depend on that timing.
        ("compile", {"base": "n2", "drafts": [broken], "check": "lean"}, "n8"),
        ("goal", {"node": "n2", "line": 13}, None),
        ("goal", {"node": "n2", "line": 13, "try": [FILLED, "simp"]}, None),
        ("scratch", {"from": ["n2"], "code": "theorem golden_helper : 1 = 1 := rfl"}, None),  # a scratch experiment: its id is e1, never 64 hex
        ("read", {"experiment": "e1"}, None),
        ("scratch", {"from": ["n2"], "code": "#check golden_helper", "helpers": ["e1"]}, None),
        ("diagnose", {"node": "n2"}, None),  # first call: a real traced run
        ("diagnose", {"node": "n2"}, None),  # same proof: served from the cache
        ("diagnose", {"node": "n5"}, None),  # a sketch with a hole is not closed
        ("diagnose", {"node": "n99"}, None),  # no such node
        ("read", {"hole": "n5.h1"}, None),
        ("read", {"handle": "InitStatesUpdated"}, None),  # no decl: prefix: a bad handle
        ("read", {"handle": "decl:InitStatesUpdated"}, None),
        ("read", {"node": "n3", "view": "diff", "against": "n2"}, None),
        ("read", {"node": "n7", "view": "prices"}, None),
        ("compile", {"from": ["new"], "drafts": [tokens_only], "check": "tokens"}, None),
        ("read", {"node": "n2", "view": "outline"}, None),  # this turn's output spends 90% of the limit
    ]
    return turns, len(turns) - 1


DIAGNOSE_STEP = re.compile(r"^L(\d+) (\S*) (\d+) HB: (.+)$")
DISCLAIMER_START = "Shares come from a slower traced run"


def check_diagnose_reply(case: unittest.TestCase, shown: str) -> None:
    """A closed node's diagnose reply: step lines with percent parts only, then the disclaimer as the last line."""
    lines = [line for line in shown.splitlines() if line.strip()]
    case.assertTrue(lines[-1].startswith(DISCLAIMER_START) or any(item.startswith(DISCLAIMER_START) for item in lines[-3:]), shown)
    token_lines = [line for line in lines if re.match(r"^L\d+ \d+ tok: ", line)]
    case.assertTrue(token_lines, shown)
    steps = [line for line in lines if re.match(r"^L\d+ ", line) and line not in token_lines]
    case.assertTrue(steps, shown)
    for line in steps:
        match = DIAGNOSE_STEP.match(line)
        case.assertIsNotNone(match, line)
        parts = [part.strip() for part in match.group(4).split(",")]
        for part in parts:
            case.assertRegex(part, r"^\S+ \d+%$", line)
    # Absolute traced numbers (milliseconds, trace counts) never reach the model.
    case.assertNotRegex(shown, r"\d+(?:\.\d+)?\s?(?:ms|µs|us)\b|\bseconds\b")
    case.assertEqual(sorted(set(LEAKED_ID.findall(shown))), [], shown)
    case.assertNotRegex(shown, PYTHON_NONE)
    case.assertNotIn("internal_error", shown)


@slow
@unittest.skipUnless(PI_AVAILABLE, "pi and the Strata fixture are required")
class GoldenSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        turns, cls.spend_turn = script()
        steps = [
            cheap_tool(name, arguments, **({"output": SPEND_90_PCT} if index == cls.spend_turn else {}))
            for index, (name, arguments, _) in enumerate(turns)
        ]
        # The model thinks before its closing text-only turn, as a real one does: only a full check kicked in the
        # background (not the closing drain) can land in that window. The fake answers faster than Lean checks.
        cls.turns = turns
        # The text-only turn continues the run; a final read crosses the limit and ends it.
        closing = [{"text": "done", "delay_ms": FINISH_THINKING_MS}, cheap_tool("read", {"view": "map"}, output=same_usd(20_000))]
        cls.run_ = FakeRun([*steps, *closing], session=True, timeout=1800)
        try:
            cls.run_.run(guard=False)  # every guard condition is asserted below, each on its own
            cls.requests = cls.run_.requests
            cls.journal = cls.run_.jsonl("trace-journal.jsonl")
            cls.ledger = cls.run_.jsonl("ledger.jsonl")
            cls.summary = cls.run_.json("cost.json") if (cls.run_.directory / "cost.json").exists() else {}
            cls.problems = cls.run_.health_problems()
            if os.environ.get("ARENA_GOLDEN_DUMP"):  # keep the replayed session for reading by hand
                shutil.copytree(cls.run_.directory, os.environ["ARENA_GOLDEN_DUMP"], dirs_exist_ok=True)
            cls.tool_errors_log = (cls.run_.directory / "tool-errors.log").exists()
        finally:
            cls.run_.cleanup()

    def results(self) -> list[dict]:
        return [row for row in self.journal if row.get("kind") == "tool_result"]

    def contexts(self) -> list[dict]:
        return [row for row in self.journal if row.get("kind") == "context_message"]

    def delivered(self) -> list[tuple[str, str]]:
        """Everything the arena wrote for the model: tool results (with their footers) and runner messages."""
        texts = [
            (
                f"{row.get('name')} {row.get('tool_call_id')}",
                f"{row.get('delivered_text') or ''}\n{row.get('footer') or ''}",
            )
            for row in self.results()
        ]
        texts += [(f"context message {index}", row.get("content") or "") for index, row in enumerate(self.contexts())]
        if self.requests:
            texts += [
                (f"user message {index}", message_text(message))
                for index, message in enumerate(self.requests[-1]["messages"])
                if message["role"] == "user"
            ]
        return texts

    def test_every_scripted_turn_reached_the_model_and_the_limit_ended_the_run(self):
        # Every tool turn, the text-only turn and the limit-crossing read reached the model.
        self.assertEqual(len(self.requests), len(self.turns) + 2, self.run_.stdout[-2000:])
        self.assertEqual([row.get("name") for row in self.results()], [name for name, _, _ in self.turns] + ["read"])
        self.assertEqual(self.summary.get("stop_reason"), "spend_threshold", self.run_.stdout[-2000:])

    def test_no_tool_result_is_an_internal_error(self):
        self.assertEqual(self.problems, [])
        for row in self.results():
            with self.subTest(tool=row.get("name"), call=row.get("tool_call_id")):
                self.assertNotIn("internal_error", json.dumps(row, ensure_ascii=False), row.get("delivered_text"))

    def test_every_filing_compile_filed_its_node_in_order(self):
        compiles = [row for row in self.results() if row.get("name") == "compile"]
        expected = [node for name, _, node in self.turns if name == "compile"]
        self.assertEqual(len(compiles), len(expected))
        filed = []
        for row, nodes in zip(compiles, expected, strict=True):
            items = ((row.get("result") or {}).get("details") or {}).get("items") or []
            got = [item.get("node") for item in items]
            with self.subTest(call=row.get("tool_call_id"), expected=nodes):
                if nodes is None:
                    self.assertEqual([node for node in got if node], [], row.get("delivered_text"))
                else:
                    self.assertEqual(got, nodes.split(), row.get("delivered_text"))
                    filed += [node for node in got if node]
        numbers = [int(node[1:]) for node in filed if re.fullmatch(r"n\d+", node or "")]
        self.assertEqual(numbers, sorted(set(numbers)), filed)

    def test_delivered_text_names_nodes_only_as_nk(self):
        for where, text in self.delivered():
            with self.subTest(where=where):
                self.assertEqual(sorted(set(LEAKED_ID.findall(text))), [], text[:3000])

    def test_scratch_experiments_are_named_e1_and_read_back_by_that_name(self):
        scratch = [row for row in self.results() if row.get("name") == "scratch"]
        self.assertEqual(len(scratch), 2, [row.get("delivered_text") for row in scratch])
        self.assertIn("experiment e1;", scratch[0].get("delivered_text") or "")
        read = [row for row in self.results() if row.get("name") == "read" and "experiment e1" in (row.get("delivered_text") or "")]
        self.assertTrue(read, "reading e1 did not return the experiment")

    def test_delivered_text_never_shows_python_none(self):
        for where, text in self.delivered():
            with self.subTest(where=where):
                lines = [line for line in text.splitlines() if PYTHON_NONE.search(line)]
                self.assertEqual(lines, [])

    def test_a_full_check_ran_before_the_final_model_response(self):
        full = [
            row
            for row in self.ledger
            if row.get("kind") == "evaluation" and (row.get("result") or {}).get("mode") == "full"
        ]
        self.assertTrue(full, self.run_.stdout[-1500:])
        responses = [row["ts"] for row in self.journal if row.get("kind") == "response"]
        self.assertLess(full[0]["ts"], responses[-1] / 1000, "the full check waited for the closing drain")

    def test_finish_is_unmentioned_until_the_final_tenth_and_the_tool_list_never_changes(self):
        before, after = self.requests[: self.spend_turn + 1], self.requests[self.spend_turn + 1 :]
        self.assertTrue(after, "no request was sent inside the final tenth")
        # The session's own tool list (the orchestrator's, with the team tools) is fixed from the first request on.
        first = set(offered_tools(self.requests[0]))
        self.assertLessEqual(START_TOOLS, first)
        for request in before:
            with self.subTest(request=request["index"]):
                self.assertEqual(set(offered_tools(request)), first)
                for definition in request["tool_definitions"]:
                    self.assertNotRegex(json.dumps(definition, ensure_ascii=False), STOP_TEXT, definition["name"])
                for message in request["messages"]:
                    if message["role"] != "assistant":
                        self.assertNotRegex(message_text(message), STOP_TEXT, message["role"])
        for request in after:
            with self.subTest(request=request["index"]):
                self.assertEqual(set(offered_tools(request)), first)

    def test_run_state_arrives_in_one_context_message_per_turn_not_in_tool_replies(self):
        from arena import text

        contexts = self.contexts()
        self.assertTrue(contexts, "no context message was sent")
        heads = [text.render(f"replies/tools.{key}") for key in ("section_updates", "section_cards", "section_map")]
        for row in self.results():
            with self.subTest(result=row.get("tool_call_id")):
                shown = row.get("delivered_text") or ""
                for head in heads:
                    self.assertNotIn(head, shown)
        sent = "\n".join(message_text(message) for message in self.requests[-1]["messages"] if message["role"] != "assistant")
        for row in contexts:
            with self.subTest(context=row.get("id")):
                self.assertIn(row["content"].strip().splitlines()[0], sent)

    def diagnoses(self) -> list[dict]:
        return [row for row in self.results() if row.get("name") == "diagnose"]

    def test_diagnose_reply_names_shares_not_absolute_traced_numbers(self):
        check_diagnose_reply(self, self.diagnoses()[0].get("delivered_text") or "")

    def test_diagnose_repeat_is_cached_with_identical_text_and_a_ledger_row(self):
        first, second = self.diagnoses()[:2]
        self.assertEqual(first.get("delivered_text"), second.get("delivered_text"))
        rows = [row for row in self.ledger if row.get("kind") == "diagnose"]
        self.assertEqual(len(rows), 2, rows)
        self.assertFalse(rows[0].get("cached"), rows[0])
        self.assertIn("split", rows[0])
        self.assertGreater(rows[0]["seconds"], 0)
        self.assertIs(rows[1].get("cached"), True, rows[1])
        self.assertNotIn("seconds", rows[1])  # a repeat does no work
        rejected = [row for row in self.ledger if row.get("kind") == "rejected" and row.get("tool") == "diagnose"]
        self.assertEqual([row.get("code") for row in rejected], ["not_closed", "unknown_node"], rejected)

    def test_diagnose_refusals_are_clean_tool_errors(self):
        _closed, _repeat, sketch, missing = self.diagnoses()
        self.assertIn("not_closed", json.dumps(sketch, ensure_ascii=False), sketch.get("delivered_text"))
        self.assertIn("n5", sketch.get("delivered_text") or "")
        self.assertIn("unknown_node", json.dumps(missing, ensure_ascii=False), missing.get("delivered_text"))
        for row in (sketch, missing):
            self.assertNotIn("internal_error", json.dumps(row, ensure_ascii=False))

    def test_warnings_show_only_what_lean_reported(self):
        placeholder = re.compile(r"\bno warnings?\b|warnings?: (?:none|0)\b|\bNone\b", re.IGNORECASE)
        for row in self.results():
            if row.get("name") not in ("goal", "read"):
                continue
            shown = row.get("delivered_text") or ""
            with self.subTest(call=row.get("tool_call_id")):
                self.assertIsNone(placeholder.search(shown), shown[:1500])
                for line in shown.splitlines():
                    if " warning" in line:
                        self.assertRegex(line.strip(), r"^(?:- )?line \d+ warning: .+|.*\bwarnings?\b.*")

    def test_diagnose_calls_are_in_the_ledger_and_the_journal(self):
        self.assertEqual(len(self.diagnoses()), 4)
        for row in self.diagnoses():
            self.assertTrue(row.get("delivered_text"))

    def test_no_tool_errors_log(self):
        self.assertFalse(self.tool_errors_log)


def diagnose_snippet() -> str:
    fixture = json.dumps(FIXTURE.read_text())
    return f"""
const filed = await tools.compile({{ from: ["new"], drafts: [{fixture}], check: "lean" }});
const node = filed.details.items[0].node;
const first = await tools.diagnose({{ node }});
const again = await tools.diagnose({{ node }});
const missing = await tools.diagnose({{ node: "n99" }});
print("FIRST<<" + first.text + ">>");
print("AGAIN<<" + again.text + ">>");
print("MISSING<<" + missing.ok + ">>");
return [first.ok, again.ok, missing.ok];
"""


@slow
@unittest.skipUnless(PI_AVAILABLE and FIXTURE.exists(), "pi and the Strata fixture are required")
class GoldenCodeModeDiagnoseTests(unittest.TestCase):
    """diagnose through the code-mode `run` tool: the same replies, cached on repeat, a refusal for a bad node."""

    @classmethod
    def setUpClass(cls):
        steps = [cheap_tool("run", {"code": diagnose_snippet()}), cheap_tool("read", {"view": "map"}, output=same_usd(2_000_000))]
        cls.run_ = FakeRun(steps, "--code-mode", "sol", timeout=1800)
        cls.run_.env["ARENA_RUN_DIR"] = str(cls.run_.directory)
        try:
            cls.run_.run(guard=False)
            cls.journal = cls.run_.jsonl("trace-journal.jsonl")
            cls.ledger = cls.run_.jsonl("ledger.jsonl")
            cls.problems = cls.run_.health_problems()
        finally:
            cls.run_.cleanup()

    def test_replies_and_ledger(self):
        self.assertEqual(self.problems, [], self.run_.stdout[-2000:])
        inner = [row for row in self.journal if row.get("kind") == "code_mode_call" and row.get("tool", row.get("name")) == "diagnose"]
        self.assertEqual(len(inner), 3, [row for row in self.journal if row.get("kind") == "code_mode_call"])
        run_reply = next(r for r in self.journal if r.get("kind") == "tool_result" and r.get("name") == "run")
        shown = run_reply.get("delivered_text") or ""
        match = re.search(r"FIRST<<(.*?)>>\s*AGAIN<<(.*?)>>\s*MISSING<<(.*?)>>", shown, re.DOTALL)
        self.assertIsNotNone(match, shown[-3000:])
        first, again, missing_ok = match.groups()
        check_diagnose_reply(self, first)
        self.assertEqual(first, again)
        self.assertEqual(missing_ok, "false")
        self.assertNotIn("internal_error", shown)
        rows = [row for row in self.ledger if row.get("kind") == "diagnose"]
        self.assertEqual([bool(row.get("cached")) for row in rows], [False, True], rows)
        rejected = [row for row in self.ledger if row.get("kind") == "rejected" and row.get("tool") == "diagnose"]
        self.assertEqual([row.get("code") for row in rejected], ["unknown_node"])
        self.assertEqual(sorted(set(LEAKED_ID.findall(shown))), [], shown[-3000:])


if __name__ == "__main__":
    unittest.main()
