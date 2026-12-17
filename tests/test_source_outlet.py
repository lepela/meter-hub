import unittest

from meter_hub.model import Bins, Today
from meter_hub.sources import outlet, parser_for

PAYLOAD = {
    "schema": "meter-outlet/1", "source": "codex", "label": "Codex",
    "updated_at": 1000.0, "last_activity_at": 990.0,
    "limits": [
        {"id": "5h", "label": "5시간", "window_minutes": 300, "used_pct": 76.0, "resets_at": 5000.0,
         "observed_at": 980.0, "unlimited": False, "basis": "observed",
         "forecast": {"rate_pct_per_hour": 30.0, "exhaust_at": 3000.0, "verdict": "exhaust_before_reset"}},
        {"id": "premium", "label": "프리미엄", "window_minutes": None, "used_pct": None, "resets_at": None,
         "observed_at": 970.0, "unlimited": True, "basis": "observed", "forecast": None},
    ],
    "minutes": {"start_ts": 60, "bucket_seconds": 60,
                "series": {"input": [1, 2], "output": [10, 20], "reasoning": [3, 3],
                           "cache_read": [999, 999], "cache_write": [5, 5], "requests": [1, 1]}},
    "today": {"since_ts": 900, "tokens": {"input": 7, "output": 8, "reasoning": 2, "cache_read": 9, "cache_write": 1},
              "requests": 4, "api_usd": {"value": 1.25, "basis": "estimated", "unpriced_requests": 0}},
    "cycle": None, "prices_version": "2026-12-16",
    "extra": {"live": {"items": [{"session_id": "s1", "state": "waiting"}], "counts": {"waiting": 1}}},
}


class OutletParseTest(unittest.TestCase):
    def test_limits_keyed_by_source_and_id(self):
        r = outlet.parse(PAYLOAD, now=1000, name="codex")
        self.assertEqual([l.key for l in r.limits], ["codex:5h", "codex:premium"])
        five, prem = r.limits
        self.assertEqual((five.label, five.used_pct, five.resets_at, five.observed_at), ("Codex 5시간", 76.0, 5000.0, 980.0))
        self.assertTrue(prem.unlimited)
        self.assertEqual((five.exhaust_at, prem.exhaust_at), (3000.0, None))     # 소진 예상 시각(허브 위젯 경고)
        self.assertIsNone(prem.used_pct)

    def test_minutes_today_cost_and_observed(self):
        r = outlet.parse(PAYLOAD, now=1000, name="codex")
        self.assertEqual(r.minute_tokens, Bins(60, 60, [11, 22]))
        self.assertEqual(r.minute_tokens_all, Bins(60, 60, [1015, 1026]))      # 입력+출력+캐시 읽기+캐시 쓰기
        self.assertEqual(r.today, Today(7, 8, 9, 1, 4))
        self.assertEqual((r.cost_today_usd, r.cost_basis, r.today_since, r.observed_at), (1.25, "estimated", 900.0, 990.0))

    def test_extra_is_kept_for_screens(self):
        r = outlet.parse(PAYLOAD, now=1000, name="claude")
        self.assertEqual(r.extra["live"]["counts"], {"waiting": 1})

    def test_missing_blocks_are_none(self):
        p = dict(PAYLOAD, minutes=None, today=None, last_activity_at=None, limits=[])
        r = outlet.parse(p, now=1000, name="agy")
        self.assertEqual((r.source, r.minute_tokens, r.today, r.cost_today_usd, r.observed_at), ("agy", None, None, None, 1000.0))

    def test_parser_for_dispatches_by_schema(self):
        p = parser_for("claude")
        self.assertEqual(p(PAYLOAD, 1000).limits[0].key, "claude:5h")          # 출처 이름은 설정 이름을 쓴다
        old = {"now": 1, "limits": {"5h": {"pct": 3, "resets_at": 9, "last_obs_ts": 1}}}
        self.assertEqual(p(old, 1).limits[0].label, "Claude 5시간")              # 옛 형식은 출처별 어댑터


if __name__ == "__main__":
    unittest.main()
