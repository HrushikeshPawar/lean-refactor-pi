"""The model names the parent(s) of every draft with `from`; the harness files the draft there and never guesses."""

import json

from unittest.mock import patch

from arena import campaign, tools
from tests.test_tools_compile import CascadeCase

ONE = "by\n  simp\n  ring\n  exact foo"
TWO = "by\n  trivial"


class NamedParentTests(CascadeCase):
    def compile(self, **request):
        return tools.compile_tool("T", "logic", request)

    def edge(self, result):
        node = tools._node("logic", result["items"][0]["node"])
        return next(e for e in campaign.events(self.directory) if e.get("kind") == "edge" and e["proof_id"] == node.proof_id)

    def proof(self, node):
        return tools._node("logic", node).proof_id

    def ledger(self):
        return [json.loads(line) for line in (self.directory / "ledger.jsonl").read_text().splitlines()]

    def test_one_named_parent_files_an_edit_of_that_node(self):
        edge = self.edge(self.compile(drafts=[ONE], **{"from": ["n1"]}))
        self.assertEqual((edge["type"], edge["from"]), ("edited_from", [self.proof("n1")]))

    def test_several_named_parents_file_a_merge_of_all_of_them(self):
        first = self.compile(drafts=[ONE], **{"from": ["n1"]})["items"][0]["node"]
        edge = self.edge(self.compile(drafts=[TWO], **{"from": ["n1", first]}))
        self.assertEqual((edge["type"], edge["from"]), ("merged_from", [self.proof("n1"), self.proof(first)]))
        reply = self.compile(drafts=[ONE + "\n  done"], **{"from": [first, "n1"]})
        self.assertIn(f"made from {first}, n1", "\n".join(reply["items"][0]["lines"]))

    def test_a_bare_node_id_and_one_new_per_draft_are_accepted(self):
        edge = self.edge(self.compile(drafts=[ONE], **{"from": "n1"}))
        self.assertEqual((edge["type"], edge["from"]), ("edited_from", [self.proof("n1")]))
        result = self.compile(drafts=[TWO, "by\n  skip", "by\n  decide"], **{"from": ["new", "new", "new"]})
        self.assertTrue(result["ok"])
        self.assertEqual(self.edge(result)["type"], "root")

    def test_new_files_a_root(self):
        edge = self.edge(self.compile(drafts=[ONE], **{"from": ["new"]}))
        self.assertEqual((edge["type"], edge["from"]), ("root", []))

    def test_missing_from_is_rejected_and_leaves_a_ledger_row(self):
        result = self.compile(drafts=[ONE])
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "from_needed")
        (row,) = [row for row in self.ledger() if row.get("kind") == "rejected"]
        self.assertEqual((row["tool"], row["code"]), ("compile", "from_needed"))
        self.assertEqual(len([e for e in self.ledger() if e.get("kind") == "edge"]), 1)  # only the reference

    def test_unknown_or_malformed_from_is_rejected(self):
        unknown = self.compile(drafts=[ONE], **{"from": ["n99"]})
        self.assertEqual((unknown["ok"], unknown["error"]["code"], "n99" in unknown["error"]["input"]), (False, "unknown_parent", True))
        for bad in ([], ["new", "n1"], [1]):
            result = self.compile(drafts=[ONE], **{"from": bad})
            self.assertEqual((result["ok"], result["error"]["code"]), (False, "bad_from"))
        mixed = self.compile(drafts=[ONE], **{"from": ["new", "n1"]})
        self.assertTrue(any("n1" in value for value in mixed["error"]["valid"]))  # node ids stay among the valid values
        kinds = [(row.get("kind"), row.get("code")) for row in self.ledger() if row.get("kind") == "rejected"]
        self.assertEqual(len(kinds), 5)

    def test_a_base_still_fixes_the_parent_without_from(self):
        edge = self.edge(self.compile(drafts=[ONE], base="n1"))
        self.assertEqual((edge["type"], edge["from"]), ("edited_from", [self.proof("n1")]))

    def test_the_closest_saved_node_is_never_one_that_did_not_compile(self):
        close = self.compile(drafts=[ONE], **{"from": ["new"]})["items"][0]["node"]
        far = self.compile(drafts=[TWO], **{"from": ["new"]})["items"][0]["node"]
        with patch.object(tools, "_never_compiled", side_effect=lambda history, node: node.id == close):
            reply = self.compile(drafts=[ONE + "\n  done"], **{"from": [far]})
        self.assertNotIn(f"Closest saved node: {close};", "\n".join(reply["items"][0]["lines"]))

    def test_the_reply_names_the_closest_saved_node_when_it_is_not_the_named_parent(self):
        close = self.compile(drafts=[ONE], **{"from": ["new"]})["items"][0]["node"]
        far = self.compile(drafts=[TWO], **{"from": ["new"]})["items"][0]["node"]
        reply = self.compile(drafts=[ONE + "\n  done"], **{"from": [far]})
        lines = "\n".join(reply["items"][0]["lines"])
        self.assertIn(f"Closest saved node: {close}; this draft is filed from {far}.", lines)
        latest = reply["items"][0]["node"]  # the nearest saved node to the next draft is the one just filed
        agreeing = self.compile(drafts=[ONE + "\n  done\n  done"], **{"from": [latest]})
        self.assertNotIn("Closest saved node", "\n".join(agreeing["items"][0]["lines"]))
