"""usage_monitor_ghcp `/api/snapshot`(docs/contracts/ghcp-outlet.md, `ghcp-outlet/2`) → Reading.

출구의 input은 이미 캐시 읽기·쓰기를 뺀 값이다. quota.remaining_pct는 남은 %다.
month(2판)가 있고 quota가 무제한이면 ghcp:premium 대신 ghcp:month 줄만 낸다. 1판(month 없음)도 읽는다.
"""
from ..model import Bins, Limit, Reading, Today, safe_int, to_epoch


def parse(payload: dict, now: float) -> Reading:
    limits = []
    q = payload.get("quota")
    month = payload.get("month")
    if q and not (q.get("unlimited") and month):
        unlimited = bool(q.get("unlimited"))
        remaining = q.get("remaining_pct")
        used = None if unlimited or not isinstance(remaining, (int, float)) else round(100 - remaining, 2)
        limits.append(Limit("ghcp:premium", "GHCP 프리미엄", used, to_epoch(q.get("reset_at")),
                            to_epoch(q.get("observed_at")), unlimited))
    if month:
        used = month.get("used_pct")
        limits.append(Limit("ghcp:month", "GHCP 월 크레딧", used if isinstance(used, (int, float)) else None,
                            to_epoch(month.get("reset_at")), to_epoch(payload.get("observed_at"))))

    minute_tokens = None
    m = payload.get("minutes")
    if m:
        s = m.get("series") or {}
        values = [safe_int(i) + safe_int(o) for i, o in zip(s.get("input") or [], s.get("output") or [])]
        minute_tokens = Bins(int(m["start_ts"]), int(m.get("bucket_seconds", 60)), values)

    today = since = None
    t = payload.get("today")
    if t:
        today = Today(safe_int(t.get("input")), safe_int(t.get("output")), safe_int(t.get("cache_read")),
                      safe_int(t.get("cache_write")), safe_int(t.get("requests")))
        since = to_epoch(t.get("since_ts"))

    return Reading("ghcp", to_epoch(payload.get("observed_at")), limits, minute_tokens, today, today_since=since)
