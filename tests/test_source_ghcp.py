import json
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today, to_epoch
from meter_hub.sources import ghcp

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ghcp.json").read_text(encoding="utf-8"))


class GhcpParseTest(unittest.TestCase):
    def test_unlimited_quota_is_unlimited_limit(self):
        r = ghcp.parse(FIXTURE, now=FIXTURE["updated_at"])
        [l] = r.limits
        self.assertEqual((l.key, l.label, l.used_pct, l.unlimited), ("ghcp:premium", "GHCP 프리미엄", None, True))
        self.assertEqual(l.resets_at, to_epoch("2026-11-01T00:00:00Z"))

    def test_limited_quota_becomes_used_percent(self):
        p = {"quota": {"unlimited": False, "remaining_pct": 70, "reset_at": "2026-11-01T00:00:00Z", "observed_at": 5}}
        [l] = ghcp.parse(p, now=10).limits
        self.assertEqual((l.used_pct, l.unlimited, l.observed_at), (30, False, 5.0))

    def test_minute_tokens_are_input_plus_output(self):
        p = {"minutes": {"start_ts": 60, "bucket_seconds": 60,
                         "series": {"input": [1, 2], "output": [10, None], "cache_read": [9, 9], "cache_write": [9, 9]}}}
        self.assertEqual(ghcp.parse(p, now=120).minute_tokens, Bins(60, 60, [11, 2]))

    def test_today_and_since(self):
        r = ghcp.parse(FIXTURE, now=FIXTURE["updated_at"])
        t = FIXTURE["today"]
        self.assertEqual(r.today, Today(t["input"], t["output"], t["cache_read"], t["cache_write"], t["requests"]))
        self.assertEqual(r.today_since, float(t["since_ts"]))
        self.assertEqual(r.observed_at, FIXTURE["observed_at"])

    def test_first_collection_error(self):
        r = ghcp.parse({"schema": "ghcp-outlet/1", "error": "첫 수집 대기 중", "updated_at": None,
                        "observed_at": None, "quota": None, "minutes": None, "today": None}, now=1)
        self.assertEqual((r.limits, r.minute_tokens, r.today, r.observed_at), ([], None, None, None))


if __name__ == "__main__":
    unittest.main()
