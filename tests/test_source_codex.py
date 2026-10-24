import json
import time
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today, local_midnight, to_epoch
from meter_hub.sources import codex

NOW = time.mktime((2026, 10, 23, 15, 0, 0, 0, 0, -1))
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "codex.json").read_text(encoding="utf-8"))


class CodexParseTest(unittest.TestCase):
    def test_limit_label_from_window_minutes(self):
        p = {"limits": [{"slot": "primary", "used_percent": 42.0, "window_minutes": 300, "resets_at": 2000,
                         "observed_at": "2026-10-23T00:00:00Z"},
                        {"slot": "secondary", "used_percent": 28.0, "window_minutes": 10080, "resets_at": 9000,
                         "observed_at": None}]}
        r = codex.parse(p, now=1000)
        self.assertEqual([(l.key, l.label, l.used_pct) for l in r.limits],
                         [("codex:primary", "Codex 5시간", 42.0), ("codex:secondary", "Codex 주간", 28.0)])

    def test_minute_tokens_subtract_cached_and_treat_none_as_zero(self):
        s = {"input_tokens": [100, None], "cached_input_tokens": [80, None], "output_tokens": [5, 7],
             "cache_write_input_tokens": [0, 0]}
        p = {"timeseries_by_period": {"1h": {"start_ts": 60, "bucket_seconds": 60, "series": s,
                                             "response_counts": [1, 1]}}}
        self.assertEqual(codex.parse(p, now=180).minute_tokens, Bins(60, 60, [25, 7]))

    def test_today_sums_only_24h_buckets_from_local_midnight(self):
        mid = local_midnight(NOW)
        start = int(mid) - 900            # 0시 직전 구간 1개 + 0시 이후 구간 2개
        s = {"input_tokens": [1000, 10, 20], "cached_input_tokens": [0, 4, 0], "output_tokens": [1000, 1, 2],
             "cache_write_input_tokens": [0, 0, 3]}
        p = {"timeseries_by_period": {"24h": {"start_ts": start, "bucket_seconds": 900, "series": s,
                                              "response_counts": [9, 1, 2]}}}
        self.assertEqual(codex.parse(p, now=NOW).today,
                         Today(input=26, output=3, cache_read=4, cache_write=3, requests=3))

    def test_today_since_is_local_midnight(self):
        p = {"timeseries_by_period": {"24h": {"start_ts": int(NOW) - 900, "bucket_seconds": 900,
                                              "series": {"output_tokens": [1]}, "response_counts": [1]}}}
        self.assertEqual(codex.parse(p, now=NOW).today_since, local_midnight(NOW))

    def test_observed_at_prefers_account_observed_at(self):
        r = codex.parse(FIXTURE, now=FIXTURE["updated_at"])
        self.assertEqual(r.observed_at, to_epoch(FIXTURE["account"]["observed_at"]))

    def test_fixture_parses_weekly_primary(self):
        r = codex.parse(FIXTURE, now=FIXTURE["updated_at"])
        self.assertEqual([l.key for l in r.limits], ["codex:primary"])
        self.assertEqual(r.limits[0].label, "Codex 주간")

    def test_first_collection_error_snapshot(self):
        r = codex.parse({"error": "첫 수집 대기 중", "limits": []}, now=1)
        self.assertEqual((r.limits, r.minute_tokens, r.today), ([], None, None))


if __name__ == "__main__":
    unittest.main()
