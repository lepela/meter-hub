import json
import unittest
from pathlib import Path

from meter_hub.model import Bins, Today
from meter_hub.sources import claude

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "claude.json").read_text(encoding="utf-8"))


class ClaudeParseTest(unittest.TestCase):
    def test_limits_keyed_by_window(self):
        r = claude.parse(FIXTURE, now=FIXTURE["now"])
        keys = [l.key for l in r.limits]
        self.assertIn("claude:5h", keys)
        five = next(l for l in r.limits if l.key == "claude:5h")
        self.assertEqual(five.label, "Claude 5시간")
        self.assertEqual(five.used_pct, FIXTURE["limits"]["5h"]["pct"])

    def test_model_window_label(self):
        p = {"now": 1, "limits": {"7d:fable": {"pct": 0, "resets_at": 9, "last_obs_ts": 1}}}
        self.assertEqual(claude.parse(p, now=1).limits[0].label, "Claude 주간 · fable")

    def test_minute_tokens_are_input_plus_output(self):
        p = {"now": 120, "limits": {}, "today": None,
             "burn": {"start_ts": 60, "minutes": 2, "series": {"input": [1, 2], "output": [10, 20],
                                                               "cache_read": [999, 999], "cache_creation": [5, 5]}}}
        self.assertEqual(claude.parse(p, now=120).minute_tokens, Bins(60, 60, [11, 22]))

    def test_today_maps_cache_creation_to_cache_write_and_cost(self):
        p = {"now": 1, "limits": {}, "burn": None,
             "today": {"requests": 3, "cost_micros_est": 2_500_000, "input": 1, "output": 2,
                       "cache_read": 3, "cache_creation": 4}}
        r = claude.parse(p, now=1)
        self.assertEqual(r.today, Today(1, 2, 3, 4, 3))
        self.assertEqual(r.cost_today_usd, 2.5)

    def test_today_since_comes_from_source(self):
        r = claude.parse(FIXTURE, now=FIXTURE["now"])
        self.assertEqual(r.today_since, FIXTURE["today"]["since_ts"])

    def test_observed_at_is_latest_limit_observation(self):
        r = claude.parse(FIXTURE, now=FIXTURE["now"])
        self.assertEqual(r.observed_at, max(v["last_obs_ts"] for v in FIXTURE["limits"].values()))

    def test_observed_at_follows_recent_activity(self):
        """Desktop 세션의 한도는 get_usage 호출 때만 들어온다. 토큰이 들어오는 동안 observed_at은 활동 시각을 따른다."""
        p = {"now": 900, "last_activity_ts": 800, "limits": {"5h": {"pct": 5, "resets_at": 9999, "last_obs_ts": 100}}}
        r = claude.parse(p, now=900)
        self.assertEqual(r.observed_at, 800)
        self.assertEqual(r.limits[0].observed_at, 100)

    def test_observed_at_keeps_limit_observation_when_activity_is_older(self):
        p = {"now": 900, "last_activity_ts": 50, "limits": {"5h": {"pct": 5, "resets_at": 9999, "last_obs_ts": 100}}}
        self.assertEqual(claude.parse(p, now=900).observed_at, 100)

    def test_observed_at_without_limits_is_activity(self):
        self.assertEqual(claude.parse({"now": 900, "last_activity_ts": 800, "limits": {}}, now=900).observed_at, 800)

    def test_null_activity_keeps_limit_observation(self):
        p = {"now": 900, "last_activity_ts": None, "limits": {"5h": {"pct": 5, "resets_at": 9999, "last_obs_ts": 100}}}
        self.assertEqual(claude.parse(p, now=900).observed_at, 100)

    def test_empty_snapshot_gives_empty_reading(self):
        r = claude.parse({"now": 5, "limits": {}}, now=5)
        self.assertEqual((r.limits, r.minute_tokens, r.today, r.observed_at), ([], None, None, None))


if __name__ == "__main__":
    unittest.main()
