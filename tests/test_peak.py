"""OpenCode Go peak pricing: the models.yaml window helpers, and the settled-price copy the extension reads. No Lean, no provider."""

import copy
import importlib
import json
import unittest
from datetime import datetime, timedelta, timezone

from arena import models

run_cli = importlib.import_module("arena.cli.run")  # `arena.cli.run` the attribute is the command function
RunOptions = run_cli.RunOptions
DEEPSEEK = "deepseek-v4.1-flash"
SOL = "gpt-6.1-sol"
SOL_OR = "gpt-6.1-sol-or"  # OpenRouter Sol: no peak block
FLASH_OR = "deepseek-v4.1-flash-or"  # OpenRouter DeepSeek: billed at peak in the same windows
THEOREM = "Core.InitsUpdatesComm"
UTC = timezone.utc
MON_PEAK = datetime(2026, 10, 26, 2, 0, tzinfo=UTC)  # Monday 02:00 UTC: inside 01:00-04:00
SAT_OFF = datetime(2026, 10, 24, 7, 0, tzinfo=UTC)  # Saturday: off-peak all day


class PeakWindowTests(unittest.TestCase):
    def test_window_boundaries_on_weekdays(self):
        at = lambda when: models.in_peak(DEEPSEEK, when)  # noqa: E731
        self.assertTrue(at(datetime(2026, 10, 26, 1, 0, tzinfo=UTC)))  # Mon 01:00 starts peak
        self.assertFalse(at(datetime(2026, 10, 26, 0, 59, 59, tzinfo=UTC)))
        self.assertTrue(at(datetime(2026, 10, 26, 3, 59, 59, tzinfo=UTC)))
        self.assertFalse(at(datetime(2026, 10, 26, 4, 0, tzinfo=UTC)))  # Mon 04:00 is off-peak
        self.assertTrue(at(datetime(2026, 10, 23, 9, 59, tzinfo=UTC)))  # Fri 09:59 peak
        self.assertFalse(at(datetime(2026, 10, 23, 10, 0, tzinfo=UTC)))  # Fri 10:00 off-peak
        self.assertFalse(at(SAT_OFF))
        self.assertFalse(at(datetime(2026, 10, 25, 2, 0, tzinfo=UTC)))  # Sunday

    def test_peak_is_read_in_utc_whatever_the_local_zone(self):
        cest = timezone(timedelta(hours=2))
        self.assertTrue(models.in_peak(DEEPSEEK, datetime(2026, 10, 26, 3, 30, tzinfo=cest)))  # 01:30 UTC
        self.assertFalse(models.in_peak(DEEPSEEK, datetime(2026, 10, 26, 6, 0, tzinfo=cest)))  # 04:00 UTC

    def test_multiplier_is_two_at_peak_and_one_otherwise(self):
        self.assertEqual(models.peak_multiplier(DEEPSEEK, MON_PEAK), 2.0)
        self.assertEqual(models.peak_multiplier(DEEPSEEK, SAT_OFF), 1.0)
        self.assertEqual(models.peak_multiplier(SOL, MON_PEAK), 1.0)  # no peak block
        self.assertFalse(models.in_peak(SOL, MON_PEAK))
        self.assertFalse(models.in_peak(SOL_OR, MON_PEAK))
        self.assertTrue(models.in_peak(FLASH_OR, MON_PEAK))

    def test_naive_times_are_refused(self):
        with self.assertRaises(ValueError):
            models.in_peak(DEEPSEEK, datetime(2026, 10, 26, 2, 0))


class PeakConfigTests(unittest.TestCase):
    def test_yaml_subset_reads_quoted_windows_and_flow_lists(self):
        parsed = models.parse('peak: {multiplier: 2, weekdays: [mon, fri], utc: ["01:00-04:00", "06:00-10:00"]}\n')
        self.assertEqual(parsed, {"peak": {"multiplier": 2, "weekdays": ["mon", "fri"], "utc": ["01:00-04:00", "06:00-10:00"]}})

    def test_pi_json_carries_the_peak_block_to_the_extension(self):
        row = json.loads(models.pi_json())["models"][DEEPSEEK]
        self.assertEqual(row["peak"], {"multiplier": 2, "weekdays": ["mon", "tue", "wed", "thu", "fri"],
                                       "utc": ["01:00-04:00", "06:00-10:00"]})
        self.assertNotIn("peak", json.loads(models.pi_json())["models"][SOL])

    def test_malformed_peak_blocks_are_refused(self):
        good = models.load()
        bad_blocks = [
            {"multiplier": 1, "weekdays": ["mon"], "utc": ["01:00-04:00"]},  # not above 1
            {"multiplier": 2, "weekdays": ["monday"], "utc": ["01:00-04:00"]},  # unknown day
            {"multiplier": 2, "weekdays": ["mon"], "utc": ["04:00-01:00"]},  # start after end
            {"multiplier": 2, "weekdays": ["mon"], "utc": ["25:00-26:00"]},  # not a clock time
            {"multiplier": 2, "weekdays": ["mon"]},  # no windows
        ]
        for block in bad_blocks:
            config = copy.deepcopy(good)
            config["models"][DEEPSEEK]["peak"] = block
            with self.subTest(block=block), self.assertRaises(models.ModelConfigError):
                models.validate(config)
