"""Old runs' saved plans stay readable."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from arena_dashboard import plans


class PlanRowsTests(unittest.TestCase):
    def test_old_plan_rows_stay_readable(self):
        with patch.object(plans.orchestration, "_history", return_value=[{"type": "plan", "version": 1}, {"type": "card"}]):
            self.assertEqual(plans.plan_rows(Path("run")), [{"type": "plan", "version": 1}])
        json.dumps(plans.STATUSES)
