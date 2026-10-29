"""Two runs warming one project at once both see its workers, not 0 (reh1: EM was judged unhealthy beside Wick)."""

import threading
import time

from tests.test_lean_session_warm import Base

SLOW_HEADER = "import X\n-- IMPORT 0.4\n"


class SharedProjectWarmTests(Base):
    def test_a_run_warming_beside_another_waits_for_its_loading_workers(self):
        session = self.session()
        replies = {}

        def warm(name):
            replies[name] = session.warm({**self.request(header=SLOW_HEADER), "slots": 2, "timeout": 30})

        first = threading.Thread(target=warm, args=("first",))
        first.start()
        self.wait_for("didOpen")  # the first run's workers exist and are loading their header
        time.sleep(0.05)
        warm("second")
        first.join()
        self.assertEqual(replies["first"]["workers"], 2)
        self.assertEqual((replies["second"]["ok"], replies["second"]["workers"]), (True, 2))
        self.assertEqual(len(self.events("didOpen")), 2)  # the second run opened no workers of its own
