import json
import time
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today, local_midnight
from meter_hub.sources import kimi

NOW = time.mktime((2026, 10, 23, 15, 0, 0, 0, 0, -1))
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "kimi.json").read_text(encoding="utf-8"))


class KimiParseTest(unittest.TestCase):
    def test_quota_ratio_becomes_percent_and_last_sample_is_observed_at(self):
        p = {"quota": {"windows": {"limit5h": {"reset_at": "2026-10-23T12:00:00Z",
                                               "series": [[1_792_740_000_000, 0.05], [1_792_740_600_000, 0.09]]}}}}
        r = kimi.parse(p, now=1_792_741_000)
        self.assertEqual([(l.key, l.label, l.used_pct) for l in r.limits], [("kimi:limit5h", "Kimi 5시간", 9.0)])
        self.assertEqual(r.observed_at, 1_792_740_600.0)

    def test_request_bins_sum_models_per_bin(self):
        p = {"window5h": {"start": 1_000_000, "bin_ms": 600_000, "bins": [{"k2": 1, "k3": 2}, {}]}}
        self.assertEqual(kimi.parse(p, now=0).request_bins, Bins(1000, 600, [3, 0]))

    def test_today_from_daily_row_matching_local_date(self):
        today = time.strftime("%Y-%m-%d", time.localtime(NOW))
        p = {"daily": [{"date": "2026-10-22", "count": 9, "input_other": 9, "output": 9, "cache_read": 9,
                        "cache_creation": 9},
                       {"date": today, "count": 2, "input_other": 10, "output": 3, "cache_read": 50,
                        "cache_creation": 4}]}
        self.assertEqual(kimi.parse(p, now=NOW).today, Today(10, 3, 50, 4, 2))

    def test_today_since_is_local_midnight(self):
        self.assertEqual(kimi.parse({"daily": []}, now=NOW).today_since, local_midnight(NOW))

    def test_no_today_row_gives_zero_today(self):
        self.assertEqual(kimi.parse({"daily": []}, now=NOW).today, Today(0, 0, 0, 0, 0))

    def test_cold_start_payload(self):
        r = kimi.parse({"window5h": None, "quota": {"windows": {}}, "daily": []}, now=NOW)
        self.assertEqual((r.limits, r.request_bins, r.minute_tokens), ([], None, None))

    def test_fixture_window_labels(self):
        r = kimi.parse(FIXTURE, now=FIXTURE["generated_at"])
        self.assertEqual(sorted(l.label for l in r.limits), ["Kimi 5시간", "Kimi 월 전체", "Kimi 월 코드"])


if __name__ == "__main__":
    unittest.main()
