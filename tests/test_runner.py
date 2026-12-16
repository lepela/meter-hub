import json
import threading
import unittest
from pathlib import Path

from meter_hub.fetch import FetchError, StreamTimeout
from meter_hub.runner import FixtureRunner, SourceRunner

FIXTURES = Path(__file__).parent / "fixtures"
CLAUDE_FIXTURE = json.loads((FIXTURES / "claude.json").read_text(encoding="utf-8"))
CLAUDE_FIXTURE_LAST_OBS = max(v["last_obs_ts"] for v in CLAUDE_FIXTURE["limits"].values())


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _raise_or(value):
    if isinstance(value, Exception):
        raise value
    return value


class SourceRunnerTest(unittest.TestCase):
    def runner(self, **kw):
        args = dict(name="claude", url="http://127.0.0.1:4318/api/snapshot", sse_url=None, poll_seconds=30,
                    idle_after=600, on_change=lambda: None, clock=FakeClock(CLAUDE_FIXTURE_LAST_OBS + 1),
                    get_json=lambda url, timeout=10: CLAUDE_FIXTURE)
        args.update(kw)
        return SourceRunner(**args)

    def claude_state(self, activity_age):
        """한도 관측은 34분 전, 최근 활동은 activity_age초 전인 Claude 출구의 신선도."""
        now = 1_792_742_700
        payload = {"now": now, "last_activity_ts": now - activity_age,
                   "limits": {"5h": {"pct": 5, "resets_at": now + 3600, "last_obs_ts": now - 2040}}}
        r = self.runner(clock=FakeClock(now), get_json=lambda url, timeout=10: payload)
        r.poll_once()
        return r.status().state

    def test_claude_is_ok_while_tokens_flow_even_if_limit_observation_is_old(self):
        self.assertEqual(self.claude_state(activity_age=10), "ok")

    def test_claude_is_idle_when_activity_is_also_old(self):
        self.assertEqual(self.claude_state(activity_age=1200), "idle")

    def test_three_failures_mark_down_and_success_recovers(self):
        calls = iter([FetchError("x")] * 3 + [CLAUDE_FIXTURE])
        r = self.runner(get_json=lambda url, timeout=10: _raise_or(next(calls)))
        for _ in range(2):
            r.poll_once()
        self.assertNotEqual(r.status().state, "down")
        r.poll_once()
        self.assertEqual(r.status().state, "down")
        r.poll_once()
        self.assertEqual((r.status().state, r.status().failures), ("ok", 0))

    def test_old_observation_is_idle_not_down(self):
        r = self.runner(idle_after=600, clock=FakeClock(CLAUDE_FIXTURE_LAST_OBS + 601))
        r.poll_once()
        self.assertEqual(r.status().state, "idle")

    def test_parse_error_counts_as_failure(self):
        r = self.runner(get_json=lambda url, timeout=10: {"limits": "not-a-dict"})
        r.poll_once()
        self.assertEqual(r.status().failures, 1)

    def test_handle_event_updates_reading_and_calls_on_change(self):
        seen = []
        r = self.runner(on_change=lambda: seen.append(1))
        r.handle_event(json.dumps(CLAUDE_FIXTURE))
        self.assertIsNotNone(r.reading)
        self.assertEqual(seen, [1])

    def test_failure_keeps_last_reading(self):
        calls = iter([CLAUDE_FIXTURE, FetchError("x")])
        r = self.runner(get_json=lambda url, timeout=10: _raise_or(next(calls)))
        r.poll_once()
        r.poll_once()
        self.assertIsNotNone(r.reading)
        self.assertEqual(r.status().last_error, "x")

    def test_before_first_success_state_is_idle(self):
        self.assertEqual(self.runner().status().state, "idle")

    def test_sse_loop_timeout_reconnects_without_failure(self):
        stop = threading.Event()
        attempts = []

        def fake_sse(url, timeout=90):
            attempts.append(1)
            if len(attempts) == 1:
                raise StreamTimeout("idle")
            yield "snapshot", json.dumps(CLAUDE_FIXTURE)
            stop.set()

        r = self.runner(sse_url="http://127.0.0.1:4318/stream", iter_sse=fake_sse)
        r._stop = stop
        r._loop()
        self.assertEqual((len(attempts), r.status().failures), (2, 0))
        self.assertIsNotNone(r.reading)


    def test_sse_outlet_event_uses_common_adapter(self):
        from tests.test_source_outlet import PAYLOAD
        stop = threading.Event()

        def fake_sse(url, timeout=90):
            yield "heartbeat", "{}"
            yield "outlet", json.dumps(PAYLOAD)
            stop.set()

        r = self.runner(sse_url="http://127.0.0.1:4318/api/outlet/events", iter_sse=fake_sse,
                        get_json=lambda url, **kw: _raise_or(FetchError("SSE 뒤 조회는 실패")))
        r._stop = stop
        r._loop()
        self.assertEqual([l.key for l in r.reading.limits], ["claude:5h", "claude:premium"])

    def test_sse_loop_survives_unexpected_exception(self):
        stop = threading.Event()
        attempts = []

        def fake_sse(url, timeout=90):
            attempts.append(1)
            if len(attempts) == 1:
                raise RuntimeError("전송 중 예상하지 못한 오류")
            stop.set()
            return iter(())

        r = self.runner(sse_url="http://127.0.0.1:4318/stream", iter_sse=fake_sse,
                        get_json=lambda url, timeout=10: _raise_or(FetchError("down")))
        r._stop = stop
        r._loop()
        self.assertEqual(len(attempts), 2)
        self.assertGreaterEqual(r.status().failures, 1)


class FixtureRunnerTest(unittest.TestCase):
    def test_fixture_runner_reads_file_and_is_ok(self):
        r = FixtureRunner("claude", FIXTURES / "claude.json", clock=FakeClock(0))
        self.assertEqual(r.status().state, "ok")
        self.assertEqual(r.reading.source, "claude")

    def test_fixture_runner_missing_file_is_down(self):
        self.assertEqual(FixtureRunner("agy", Path("nope.json")).status().state, "down")


if __name__ == "__main__":
    unittest.main()
