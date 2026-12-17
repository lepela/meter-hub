import threading
import time
import unittest

from meter_hub.config import load_config
from meter_hub.history import MinuteBuffer
from meter_hub.model import Bins, Limit, Reading, Today, local_midnight
from meter_hub.runner import SourceStatus
from meter_hub.state import Hub, build_state

NOW = 1_792_742_700          # 분 경계(60의 배수)


class FakeRunner:
    def __init__(self, reading, state="ok"):
        self.reading = reading
        self._state = state

    def status(self):
        return SourceStatus(self._state, 3 if self._state == "down" else 0, None, None)


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def config(limits=None):
    c = load_config(None)
    if limits is not None:
        c.limits = limits
    return c


def lim(key, resets_at=NOW + 3600):
    return Limit(key, key, 10.0, resets_at, NOW - 60)


class BuildStateTest(unittest.TestCase):
    def build(self, runners, buffers=None, cfg=None):
        return build_state(runners, buffers or {}, cfg or config(), NOW, started_at=NOW - 100)

    def test_limits_follow_config_order_and_skip_missing(self):
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h")])),
                   "agy": FakeRunner(Reading("agy", limits=[lim("agy:5h")]))}
        s = self.build(runners, cfg=config(["agy:5h", "claude:5h", "azsql:prod"]))
        self.assertEqual([l["key"] for l in s["limits"]], ["agy:5h", "claude:5h"])

    def test_old_config_with_only_ghcp_premium_shows_month_row(self):
        """예전 기본 목록(ghcp:premium만)을 복사한 설정에서도 2판의 ghcp:month 줄이 그 자리에 보인다."""
        runners = {"ghcp": FakeRunner(Reading("ghcp", limits=[lim("ghcp:month")]))}
        s = self.build(runners, cfg=config(["ghcp:premium", "azsql:prod"]))
        self.assertEqual([l["key"] for l in s["limits"]], ["ghcp:month"])

    def test_ghcp_month_is_not_shown_twice(self):
        runners = {"ghcp": FakeRunner(Reading("ghcp", limits=[lim("ghcp:month")]))}
        s = self.build(runners, cfg=config(["ghcp:premium", "ghcp:month"]))
        self.assertEqual([l["key"] for l in s["limits"]], ["ghcp:month"])

    def limit_row_state(self, source, age, state="ok"):
        key = f"{source}:w"
        runners = {source: FakeRunner(Reading(source, limits=[Limit(key, key, 10.0, NOW + 3600, NOW - age)]),
                                      state=state)}
        s = self.build(runners, cfg=config([key]))
        self.assertEqual(s["limits_all"][0]["source_state"], s["limits"][0]["source_state"])
        return s["limits"][0]["source_state"], s["sources"][source]["state"]

    def test_old_limit_row_is_idle_while_source_is_ok(self):
        """출처는 연결됨이어도 그 한도 값이 오래됐으면 줄에 「관측 n분 전」이 붙도록 줄만 유휴로 둔다."""
        self.assertEqual(self.limit_row_state("claude", age=2040), ("idle", "ok"))

    def test_fresh_limit_row_stays_ok(self):
        self.assertEqual(self.limit_row_state("claude", age=60), ("ok", "ok"))

    def test_azsql_row_is_not_judged_by_metric_time(self):
        """Azure SQL의 as_of는 지표 시각이라 몇 시간 늦는 것이 정상이다(실측 6.5시간). 줄을 유휴로 두지 않는다."""
        self.assertEqual(self.limit_row_state("azsql", age=23_460), ("ok", "ok"))

    def test_other_source_row_follows_source_state(self):
        self.assertEqual(self.limit_row_state("codex", age=2040), ("ok", "ok"))

    def test_old_limit_row_stays_down_when_source_is_down(self):
        self.assertEqual(self.limit_row_state("claude", age=2040, state="down"), ("down", "down"))

    def test_disabled_source_limits_are_dropped(self):
        cfg = config(["agy:5h", "claude:5h"])
        next(x for x in cfg.sources if x.name == "agy").enabled = False
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h")])),
                   "agy": FakeRunner(Reading("agy", limits=[lim("agy:5h")]))}
        self.assertEqual([l["key"] for l in self.build(runners, cfg=cfg)["limits"]], ["claude:5h"])

    def test_reset_passed_flag(self):
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h", resets_at=NOW - 1)]))}
        self.assertTrue(self.build(runners)["limits"][0]["reset_passed"])

    def test_rate_now_with_cache_uses_its_own_buffer(self):
        plain, full = MinuteBuffer(), MinuteBuffer()
        plain.merge(Bins(NOW - 5 * 60, 60, [10, 10, 10, 10, 10, 0]))
        full.merge(Bins(NOW - 5 * 60, 60, [500, 500, 500, 500, 500, 0]))
        s = build_state({}, {"claude": plain}, config(), NOW, started_at=NOW - 100, buffers_all={"claude": full})
        self.assertEqual((s["rate_now"], s["rate_now_all"]), (10, 500))

    def test_rate_now_excludes_current_minute(self):
        claude = MinuteBuffer()
        claude.merge(Bins(NOW - 5 * 60, 60, [10, 10, 10, 10, 10, 999]))
        s = self.build({}, buffers={"claude": claude, "codex": MinuteBuffer()})
        self.assertEqual(s["rate_now"], 10)
        self.assertEqual(len(s["minutes"]["series"]["claude"]), 180)
        self.assertEqual(s["minutes"]["series"]["claude"][-1], 999)

    def test_today_totals_exclude_cache(self):
        runners = {"claude": FakeRunner(Reading("claude", today=Today(1, 2, 100, 100, 3), cost_today_usd=1.5)),
                   "agy": FakeRunner(Reading("agy", today=Today(10, 20, 500, 0, 4)))}
        t = self.build(runners)["today"]
        self.assertEqual((t["tokens"], t["requests"], t["cost_usd"]), (33, 7, 1.5))
        self.assertEqual(t["by_source"]["agy"]["cache_read"], 500)

    def test_source_dashboard_is_meter_base_url(self):
        runners = {"codex": FakeRunner(Reading("codex"))}
        s = self.build(runners)
        self.assertEqual(s["sources"]["codex"]["dashboard"], "http://127.0.0.1:8766/")

    def test_claude_live_sessions_pass_through(self):
        live = {"items": [{"session_id": "s1", "state": "decision"}], "counts": {"decision": 1}}
        runners = {"claude": FakeRunner(Reading("claude", extra={"live": live})),
                   "codex": FakeRunner(Reading("codex"))}
        s = self.build(runners)
        self.assertEqual(s["sources"]["claude"]["live"], live)
        self.assertNotIn("live", s["sources"]["codex"])

    def test_recent_sessions_pass_through_for_codex_and_ghcp(self):
        rows = [{"id": str(i), "link": f"codex://threads/{i}"} for i in range(7)]
        runners = {"codex": FakeRunner(Reading("codex", extra={"sessions": rows})),
                   "ghcp": FakeRunner(Reading("ghcp", extra={"sessions": "깨진 값"}))}
        s = self.build(runners)
        self.assertEqual([r["id"] for r in s["sources"]["codex"]["sessions"]], ["0", "1", "2", "3", "4"])
        self.assertNotIn("sessions", s["sources"]["ghcp"])

    def test_cost_total_sums_every_source_with_cost(self):
        runners = {"claude": FakeRunner(Reading("claude", today=Today(1, 2, 0, 0, 3), cost_today_usd=1.5,
                                                cost_basis="reported")),
                   "codex": FakeRunner(Reading("codex", today=Today(1, 1, 0, 0, 1), cost_today_usd=0.25,
                                               cost_basis="estimated")),
                   "agy": FakeRunner(Reading("agy", today=Today(1, 1, 0, 0, 1)))}
        t = self.build(runners)["today"]
        self.assertEqual((t["cost_usd"], t["cost_estimated"]), (1.75, True))
        self.assertEqual(t["cost_missing"], ["agy"])            # 오늘 값은 있는데 비용이 없는 출처
        self.assertEqual(t["cost_by_source"], {"claude": {"usd": 1.5, "basis": "reported"},
                                               "codex": {"usd": 0.25, "basis": "estimated"}})

    def test_yesterdays_today_is_not_counted_after_midnight(self):
        midnight = local_midnight(NOW)
        runners = {"agy": FakeRunner(Reading("agy", today=Today(100, 20, 0, 0, 3), today_since=midnight - 86400),
                                      state="down"),
                   "claude": FakeRunner(Reading("claude", today=Today(1, 2, 0, 0, 1), today_since=midnight))}
        t = self.build(runners)["today"]
        self.assertEqual((t["tokens"], t["requests"], sorted(t["by_source"])), (3, 1, ["claude"]))

    def test_today_lists_missing_and_stale_sources(self):
        midnight = local_midnight(NOW)
        runners = {"claude": FakeRunner(Reading("claude", today=Today(1, 1, 0, 0, 1), today_since=midnight)),
                   "codex": FakeRunner(Reading("codex", today=Today(2, 2, 0, 0, 1), today_since=midnight),
                                       state="down"),
                   "agy": FakeRunner(None, state="down"),
                   "azsql": FakeRunner(Reading("azsql"))}
        t = self.build(runners)["today"]
        self.assertEqual((t["missing"], t["stale"]), (["agy"], ["codex"]))

    def test_disabled_source_is_not_missing(self):
        cfg = config()
        next(x for x in cfg.sources if x.name == "agy").enabled = False
        runners = {"claude": FakeRunner(Reading("claude", today=Today(1, 1, 0, 0, 1))),
                   "agy": FakeRunner(None, state="down")}
        self.assertEqual(self.build(runners, cfg=cfg)["today"]["missing"], [])

    def test_rate_down_lists_down_stacked_sources(self):
        runners = {"claude": FakeRunner(Reading("claude"), state="down"), "codex": FakeRunner(Reading("codex"))}
        self.assertEqual(self.build(runners)["rate_down"], ["claude"])

    def test_ghcp_is_stacked_and_counted_today(self):
        midnight = local_midnight(NOW)
        ghcp = MinuteBuffer()
        ghcp.merge(Bins(NOW - 5 * 60, 60, [5, 5, 5, 5, 5, 0]))
        runners = {"ghcp": FakeRunner(Reading("ghcp", today=Today(10, 2, 0, 0, 3), today_since=midnight))}
        s = self.build(runners, buffers={"claude": MinuteBuffer(), "codex": MinuteBuffer(), "ghcp": ghcp})
        self.assertEqual(s["rate_now"], 5)
        self.assertIn("ghcp", s["minutes"]["series"])
        self.assertEqual((s["today"]["tokens"], s["today"]["requests"]), (12, 3))

    def test_down_ghcp_is_in_rate_down(self):
        runners = {"ghcp": FakeRunner(Reading("ghcp"), state="down")}
        self.assertEqual(self.build(runners)["rate_down"], ["ghcp"])

    def test_down_source_keeps_last_values(self):
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h")]), state="down")}
        s = self.build(runners)
        self.assertEqual(s["limits"][0]["source_state"], "down")
        self.assertEqual(s["sources"]["claude"]["state"], "down")

    def test_down_source_without_reading_keeps_placeholder_rows(self):
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h")])),
                   "agy": FakeRunner(None, state="down")}
        s = self.build(runners, cfg=config(["claude:5h", "agy:5h", "agy:7d"]))
        rows = [(l["key"], l["label"], l["used_pct"], l["source_state"]) for l in s["limits"]]
        self.assertEqual(rows, [("claude:5h", "claude:5h", 10.0, "ok"),
                                ("agy:5h", "agy · 5h", None, "down"),
                                ("agy:7d", "agy · 7d", None, "down")])

    def test_idle_source_without_reading_has_no_placeholder(self):
        s = self.build({"agy": FakeRunner(None, state="idle")}, cfg=config(["agy:5h"]))
        self.assertEqual(s["limits"], [])

    def test_started_at_and_no_request_strip(self):
        s = self.build({"agy": FakeRunner(Reading("agy"))})
        self.assertNotIn("kimi_requests", s)
        self.assertEqual(s["started_at"], NOW - 100)
        self.assertEqual(s["layout"], {"default": "a", "rotate_seconds": 0})

    def test_runner_without_reading(self):
        s = self.build({"codex": FakeRunner(None, state="idle")})
        self.assertEqual((s["limits"], s["sources"]["codex"]["observed_at"]), ([], None))

    def test_limits_all_lists_every_window_in_source_order(self):
        runners = {"agy": FakeRunner(Reading("agy", limits=[lim("agy:7d:pro"), lim("agy:5h")])),
                   "codex": FakeRunner(Reading("codex", limits=[lim("codex:primary")])),
                   "claude": FakeRunner(Reading("claude", limits=[lim("claude:5h"), lim("claude:7d:fable"),
                                                                  lim("claude:7d")]))}
        s = self.build(runners)
        self.assertEqual([l["key"] for l in s["limits_all"]],
                         ["claude:5h", "claude:7d:fable", "claude:7d", "codex:primary", "agy:7d:pro", "agy:5h"])
        self.assertEqual(s["limits_all"][0]["source_state"], "ok")

    def test_limits_all_ignores_config_list(self):
        runners = {"claude": FakeRunner(Reading("claude", limits=[lim("claude:5h"), lim("claude:7d")]))}
        s = self.build(runners, cfg=config(["claude:5h"]))
        self.assertEqual([l["key"] for l in s["limits"]], ["claude:5h"])
        self.assertEqual([l["key"] for l in s["limits_all"]], ["claude:5h", "claude:7d"])

    def test_limits_all_placeholder_for_down_source_without_reading(self):
        s = self.build({"agy": FakeRunner(None, state="down")})
        self.assertEqual(s["limits_all"], [{"key": "agy:", "label": "agy", "used_pct": None, "resets_at": None,
                                            "observed_at": None, "source_state": "down", "reset_passed": False}])

    def test_limits_all_skips_disabled_and_idle_without_reading(self):
        cfg = config()
        next(x for x in cfg.sources if x.name == "codex").enabled = False
        runners = {"codex": FakeRunner(Reading("codex", limits=[lim("codex:primary")])),
                   "agy": FakeRunner(None, state="idle")}
        self.assertEqual(self.build(runners, cfg=cfg)["limits_all"], [])

    def test_sources_carry_launch_status(self):
        runners = {"claude": FakeRunner(None, state="down")}
        launch = {"state": "starting", "attempts": 0, "last_launch_at": NOW - 5, "last_error": None}
        s = build_state(runners, {}, config(), NOW, started_at=NOW - 100, launch_status=lambda name: launch)
        self.assertEqual(s["sources"]["claude"]["launch"], launch)
        self.assertEqual(self.build(runners)["sources"]["claude"]["launch"],
                         {"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None})

    def test_hub_state_uses_supervisor_status(self):
        hub = Hub(config(), {"claude": FakeRunner(None, state="down")}, clock=FakeClock(NOW))
        self.assertIsNone(hub.supervisor)
        self.assertEqual(hub.state()["sources"]["claude"]["launch"]["state"], "off")

        class FakeSupervisor:
            def status(self, name):
                return {"state": "stopped", "attempts": 3, "last_launch_at": NOW - 600, "last_error": "x"}
        hub.supervisor = FakeSupervisor()
        self.assertEqual(hub.state()["sources"]["claude"]["launch"]["state"], "stopped")


class HubTest(unittest.TestCase):
    def test_hub_notify_throttles_to_one_per_second(self):
        clock = FakeClock(NOW)
        hub = Hub(config(), {"claude": FakeRunner(Reading("claude"))}, clock=clock)
        q = hub.subscribe()
        for _ in range(3):
            hub.notify()
            clock.t += 0.1
        self.assertEqual(q.qsize(), 1)
        clock.t += 1.1
        hub.notify()
        self.assertEqual(q.qsize(), 2)

    def test_notify_merges_minute_tokens_into_buffer(self):
        clock = FakeClock(NOW)
        reading = Reading("claude", minute_tokens=Bins(NOW - 60, 60, [7, 8]))
        hub = Hub(config(), {"claude": FakeRunner(reading)}, clock=clock)
        hub.notify()
        self.assertEqual(hub.state()["minutes"]["series"]["claude"][-2:], [7, 8])

    def test_concurrent_notify_does_not_overwrite_newer_minutes(self):
        """알림 A가 옛 Reading을 읽고 멈춘 사이 알림 B가 새 값을 병합해도, 마지막에 남는 값은 새 값이어야 한다."""
        old = Reading("claude", minute_tokens=Bins(NOW, 60, [1]))
        new = Reading("claude", minute_tokens=Bins(NOW, 60, [2]))
        paused, go = threading.Event(), threading.Event()

        class SlowRunner(FakeRunner):
            first = True

            @property
            def reading(self):
                value = self._value
                if SlowRunner.first:
                    SlowRunner.first = False
                    paused.set()
                    go.wait(5)
                return value

            @reading.setter
            def reading(self, value):
                self._value = value

        runner = SlowRunner(old)
        hub = Hub(config(), {"claude": runner}, clock=FakeClock(NOW))
        a = threading.Thread(target=hub.notify)
        a.start()
        paused.wait(5)
        runner.reading = new
        b = threading.Thread(target=hub.notify)
        b.start()
        time.sleep(0.2)
        go.set()
        a.join(5)
        b.join(5)
        self.assertEqual(hub.state()["minutes"]["series"]["claude"][-1], 2)

    def test_unsubscribe_stops_delivery(self):
        clock = FakeClock(NOW)
        hub = Hub(config(), {}, clock=clock)
        q = hub.subscribe()
        hub.unsubscribe(q)
        hub.notify()
        self.assertEqual(q.qsize(), 0)


if __name__ == "__main__":
    unittest.main()
