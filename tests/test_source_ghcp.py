import json
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today, to_epoch
from meter_hub.sources import ghcp

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ghcp.json").read_text(encoding="utf-8"))
# 1판 응답: month가 없다
V1 = {**{k: v for k, v in FIXTURE.items() if k != "month"}, "schema": "ghcp-outlet/1"}


class GhcpParseTest(unittest.TestCase):
    def test_v2_unlimited_quota_shows_month_instead_of_premium(self):
        r = ghcp.parse(FIXTURE, now=FIXTURE["updated_at"])
        [l] = r.limits
        self.assertEqual((l.key, l.label, l.used_pct, l.unlimited), ("ghcp:month", "GHCP 월 크레딧", 21.7, False))
        self.assertEqual(l.resets_at, to_epoch("2026-11-01T00:00:00Z"))
        self.assertEqual(l.observed_at, FIXTURE["observed_at"])

    def test_v2_month_without_limit_has_no_percent(self):
        p = {**FIXTURE, "month": {**FIXTURE["month"], "limit_credits": None, "used_pct": None}}
        [l] = ghcp.parse(p, now=FIXTURE["updated_at"]).limits
        self.assertEqual((l.key, l.used_pct, l.unlimited), ("ghcp:month", None, False))

    def test_v2_limited_quota_keeps_both_lines(self):
        p = {**FIXTURE, "quota": {"unlimited": False, "remaining_pct": 70, "reset_at": "2026-11-01T00:00:00Z",
                                  "observed_at": 5}}
        r = ghcp.parse(p, now=FIXTURE["updated_at"])
        self.assertEqual([(l.key, l.used_pct) for l in r.limits], [("ghcp:premium", 30), ("ghcp:month", 21.7)])

    def test_v2_month_without_quota(self):
        r = ghcp.parse({**FIXTURE, "quota": None}, now=FIXTURE["updated_at"])
        self.assertEqual([l.key for l in r.limits], ["ghcp:month"])

    def test_v1_unlimited_quota_is_unlimited_limit(self):
        r = ghcp.parse(V1, now=V1["updated_at"])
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
        for payload in (FIXTURE, V1):
            with self.subTest(schema=payload["schema"]):
                r = ghcp.parse(payload, now=payload["updated_at"])
                t = payload["today"]
                self.assertEqual(r.today, Today(t["input"], t["output"], t["cache_read"], t["cache_write"],
                                                t["requests"]))
                self.assertEqual(r.today_since, float(t["since_ts"]))
                self.assertEqual(r.observed_at, payload["observed_at"])
                self.assertEqual(len(r.minute_tokens.values), 60)

    def test_first_collection_error(self):
        empty = {"error": "첫 수집 대기 중", "updated_at": None, "observed_at": None,
                 "quota": None, "minutes": None, "today": None}
        for payload in ({**empty, "schema": "ghcp-outlet/1"}, {**empty, "schema": "ghcp-outlet/2", "month": None}):
            with self.subTest(schema=payload["schema"]):
                r = ghcp.parse(payload, now=1)
                self.assertEqual((r.limits, r.minute_tokens, r.today, r.observed_at), ([], None, None, None))


if __name__ == "__main__":
    unittest.main()
