"""Lean session limits count per run: DeepSeek compiles, model workers, and slot affinity. Uses the fake server."""

import os
import threading
import time
import unittest
from unittest.mock import patch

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

    @patch.object(lean_session, "PRIMARY_MAX_WORKERS", 3)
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

    def test_a_run_never_takes_another_runs_idle_background_worker(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
        for run in ("a", "b"):
            for thread in self.start(session, 1, run, lane="background"):
                thread.join()
        entry = self.entry(session)
        self.assertEqual(sorted(slot.run for slot in entry.lane_slots("background")), ["a", "b"])

    def test_a_runs_background_worker_closes_when_its_lease_is_released_and_the_other_keeps_its_own(self):
        session = self.session()
        for run in ("a", "b"):
            self.lease(session, run)
            for thread in self.start(session, 1, run, lane="background") + self.start(session, 1, run):
                thread.join()
        entry = self.entry(session)
        models = len(entry.lane_slots("model"))
        self.assertEqual(sorted(slot.run for slot in entry.lane_slots("background")), ["a", "b"])
        session.release("a")
        self.assertEqual([slot.run for slot in entry.lane_slots("background")], ["b"])
        self.assertEqual(len(entry.lane_slots("model")), models)  # model workers stay warm for the row's next run
        self.assertTrue(session.budget.available(background=True))


class FairAdmissionTests(Base):
    def waiter(self, seq, request_class, run):
        return lean_session._Waiter(seq, request_class, "model", None, run)

    def test_a_run_below_its_share_is_served_before_a_higher_class_of_a_run_at_its_share(self):
        waiters = [self.waiter(1, "sol_foreground", "busy"), self.waiter(2, "opportunistic", "starting")]
        held = {"busy": lean_session.PRIMARY_MIN_WORKERS, "starting": 0}
        chosen = lean_session.select_waiter(waiters, ds_compiling={}, lane="model", held=held)
        self.assertEqual(chosen.run, "starting")
        held["busy"] = 0  # both below their share: the class decides again
        chosen = lean_session.select_waiter(waiters, ds_compiling={}, lane="model", held=held)
        self.assertEqual(chosen.run, "busy")

    def test_a_starting_runs_lowest_class_request_gets_the_next_freed_worker(self):
        session = self.session(limit=2)
        done = []

        def check(run, request_class, body):
            session.check(self.request(body, run_id=run, request_class=request_class, timeout=10))
            done.append(run)

        first = [threading.Thread(target=check, args=("a", "sol_foreground", f"-- PROOF {t}\n-- {t}\n")) for t in (0.3, 1.5)]
        for thread in first:
            thread.start()
        self.wait_for("didChange", 2)
        third = threading.Thread(target=check, args=("a", "sol_foreground", "-- PROOF 0.05\n-- third\n"))
        third.start()
        starting = threading.Thread(target=check, args=("b", "opportunistic", "-- PROOF 0.05\n-- gate\n"))
        starting.start()
        for thread in (*first, third, starting):
            thread.join()
        self.assertEqual(done[1], "b")  # after a's quick first check, the starting run goes before a's third request


class AutoWorkersTests(unittest.TestCase):
    def test_the_automatic_cap_follows_cpus_and_memory_within_bounds(self):
        self.assertEqual(lean_session.workers_for(1, 4), 2)  # tiny machine
        self.assertEqual(lean_session.workers_for(64, 512), 10)  # big machine
        self.assertEqual(lean_session.workers_for(8, 21.4), 5)  # memory-bound: (21.4 - 5) / 3
        self.assertEqual(lean_session.workers_for(4, 64), 3)  # cpu-bound: cpus - 1
        with patch("os.cpu_count", return_value=64):
            self.assertTrue(2 <= lean_session.auto_workers() <= 10)
        with patch("os.cpu_count", return_value=1):
            self.assertEqual(lean_session.auto_workers(), 2)
