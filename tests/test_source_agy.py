import json
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today
from meter_hub.sources import agy

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "agy.json").read_text(encoding="utf-8"))


class AgyParseTest(unittest.TestCase):
    """usage_monitor_agy `/api/snapshot`은 usage-monitor(Claude)와 같은 모양이다."""

    def test_limits_keys_labels_and_observed(self):
        p = {"limits": {"5h": {"pct": 12, "resets_at": 2000, "last_obs_ts": 1500},
                        "7d": {"pct": 30, "resets_at": 9000, "last_obs_ts": 1400},
                        "7d:gemini-pro": {"pct": 5, "resets_at": None, "last_obs_ts": 1300}}}
        r = agy.parse(p, now=1600)
        self.assertEqual([(l.key, l.label, l.used_pct, l.resets_at, l.observed_at) for l in r.limits],
                         [("agy:5h", "agy 5시간", 12, 2000.0, 1500.0), ("agy:7d", "agy 주간", 30, 9000.0, 1400.0),
                          ("agy:7d:gemini-pro", "agy 주간 · gemini-pro", 5, None, 1300.0)])
        self.assertEqual(r.source, "agy")
        self.assertEqual(r.observed_at, 1500.0)

    def test_last_activity_counts_as_observed(self):
        r = agy.parse({"limits": {"5h": {"pct": 1, "last_obs_ts": 100}}, "last_activity_ts": 900}, now=1000)
        self.assertEqual(r.observed_at, 900.0)

    def test_minute_tokens_are_uncached_input_plus_output(self):
        p = {"burn": {"start_ts": 6000, "minutes": 3,
                      "series": {"input": [1, 2, 0], "output": [10, 0, 5], "cache_read": [99, 99, 99],
                                 "cache_creation": [7, 7, 7]}}}
        self.assertEqual(agy.parse(p, now=0).minute_tokens, Bins(6000, 60, [11, 2, 5]))

    def test_today_and_since(self):
        p = {"today": {"requests": 4, "cost_micros_est": 2_500_000, "input": 10, "output": 20, "cache_read": 300,
                       "cache_creation": 40, "since_ts": 5000}}
        r = agy.parse(p, now=6000)
        self.assertEqual(r.today, Today(10, 20, 300, 40, 4))
        self.assertEqual(r.today_since, 5000.0)
        self.assertIsNone(r.cost_today_usd)          # API 환산은 Claude만 낸다

    def test_cold_start_payload(self):
        r = agy.parse({"now": 1, "mode": "idle", "last_activity_ts": None, "limits": {}}, now=1)
        self.assertEqual((r.limits, r.minute_tokens, r.today, r.observed_at), ([], None, None, None))

    def test_fixture_parses(self):
        r = agy.parse(FIXTURE, now=FIXTURE["now"])
        self.assertEqual({l.key for l in r.limits} >= {"agy:5h", "agy:7d"}, True)
        self.assertEqual(r.minute_tokens.bin_seconds, 60)
        self.assertIsNotNone(r.today)


if __name__ == "__main__":
    unittest.main()
