"""Lean session limits count per run: DeepSeek compiles, model workers, and slot affinity. Uses the fake server."""

import os
import threading
import time
from pathlib import Path

from arena import lean_session
from tests.test_lean_session_warm import HEADER, Base


class PerRunLimitTests(Base):
    def lease(self, session, run_id):
        project = str(self.dir / "proj")
        self.assertTrue(session.lease({"run_id": run_id, "pid": os.getpid(), "primary": project})["ok"])

    def start(self, session, count, run_id, **extra):
        """`count` concurrent 0.6 s checks of one run; the threads are returned."""
        threads = [
            threading.Thread(
                target=session.check,
                args=(self.request(f"-- PROOF 0.6\n-- {run_id}{n}\n", run_id=run_id, timeout=10, **extra),),
            )
            for n in range(count)
        ]
        for thread in threads:
            thread.start()
        return threads

    def entry(self, session):
        return next(iter(session.entries.values()))

    def test_two_runs_each_get_their_own_deepseek_compile(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
        limit = lean_session.DS_LEAN_LIMIT
        threads = self.start(session, limit + 1, "a", request_class="ds_experiment")
        threads += self.start(session, 1, "b", request_class="ds_experiment")
        self.wait_for("didChange", limit + 1)  # a's limit plus b's own compile; a's extra one waits
        time.sleep(0.2)
        self.assertEqual(len(self.events("didChange")), limit + 1)
        for thread in threads:
            thread.join()
        self.assertEqual(len(self.events("didChange")), limit + 2)

    def test_a_second_run_raises_the_entrys_model_cap(self):
        session = self.session()
        self.lease(session, "a")
        entry = session._entry(self.dir / "proj", {"code": lean_session.code_sha()})
        entry.slots.extend(entry.server.doc(f"file:///s{n}.lean") for n in range(3))
        self.assertEqual(session._may_open(entry), "slots")
        self.lease(session, "b")
        self.assertIsNone(session._may_open(entry, run="b"))

    def test_one_run_cannot_hold_more_than_the_per_run_limit(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
        threads = self.start(session, lean_session.PRIMARY_MAX_WORKERS + 1, "a")
        self.wait_for("didChange", lean_session.PRIMARY_MAX_WORKERS)
        time.sleep(0.2)
        entry = self.entry(session)
        self.assertEqual(session._run_busy(entry, "a"), lean_session.PRIMARY_MAX_WORKERS)
        self.assertEqual(len(entry.slots), lean_session.PRIMARY_MAX_WORKERS)  # the fourth waits, and opens nothing
        b = self.start(session, 1, "b")  # the other run still gets a worker at once
        self.wait_for("didChange", lean_session.PRIMARY_MAX_WORKERS + 1, within=0.5)
        self.assertEqual(len(self.events("didChange")), lean_session.PRIMARY_MAX_WORKERS + 1)
        for thread in threads + b:
            thread.join()

    def test_an_idle_slot_last_used_by_the_same_run_is_preferred(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
        threads = self.start(session, 1, "a") + self.start(session, 1, "b")
        for thread in threads:
            thread.join()
        entry = self.entry(session)
        self.assertEqual({slot.run for slot in entry.slots}, {"a", "b"})
        for run in ("a", "b", "a"):
            slot = session._acquire(entry, 5, "model", HEADER, "sol_foreground", run)
            self.assertEqual(slot.run, run)
            session._release(entry, slot)


class BackgroundLaneTests(Base):
    lease = PerRunLimitTests.lease
    start = PerRunLimitTests.start
    entry = PerRunLimitTests.entry

    def test_each_leasing_run_gets_its_own_background_worker(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
        threads = self.start(session, 2, "a", lane="background") + self.start(session, 1, "b", lane="background")
        self.wait_for("didChange", 2)  # a's first and b's: a's second waits for a's worker
        time.sleep(0.2)
        entry = self.entry(session)
        self.assertEqual(len(entry.lane_slots("background")), 2)
        self.assertEqual({slot.run for slot in entry.lane_slots("background")}, {"a", "b"})
        self.assertEqual(session._run_busy(entry, "a", "background"), lean_session.OTHER_WORKERS)
        for thread in threads:
            thread.join()
