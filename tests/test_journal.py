"""The trace journal: interleaved delta chains restore against their own previous payload."""

import unittest

from arena.traces import expand_journal, post_hook_bytes


class JournalTests(unittest.TestCase):
    def test_interleaved_sessions_each_restore_against_their_own_previous_payload(self):
        import hashlib

        def row(identifier: str, text: str, base: str | None = None) -> dict:
            fields = {"kind": "request", "id": identifier, "post_hook_sha256": hashlib.sha256(text.encode()).hexdigest()}
            if base is None:
                return fields | {"post_hook_encoding": "text", "post_hook": text}
            prefix = len(base) - 1  # keeps the session's previous payload up to its closing brace
            text_end = text[prefix:]
            return fields | {
                "post_hook_encoding": "delta",
                "post_hook_prefix": prefix,
                "post_hook_suffix": 0,
                "post_hook": text_end,
            }

        orchestrator, worker = '{"s":"orch"', '{"s":"worker"'
        stored = [
            row("a1", orchestrator + "}"),
            row("w1", worker + "}"),
            row("a2", orchestrator + ',"n":2}', orchestrator + "}"),
            row("w2", worker + ',"n":2}', worker + "}"),
        ]
        self.assertEqual([item["post_hook"] for item in expand_journal(stored)][2:], [{"s": "orch", "n": 2}, {"s": "worker", "n": 2}])
        self.assertEqual(post_hook_bytes(stored)["w2"], (worker + ',"n":2}').encode())
