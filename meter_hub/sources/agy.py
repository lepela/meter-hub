"""usage_monitor_agy `/api/snapshot` → Reading.

usage-monitor(Claude)와 같은 모양이다. 한도 창은 5h·7d·7d:<모델 그룹>이다.
추정 비용(cost_micros_est)은 읽지 않는다. 화면의 API 환산은 Claude만이다.
"""
from ..model import Bins, Limit, Reading, Today, safe_int, to_epoch


def _label(window: str) -> str:
    if window == "5h":
        return "agy 5시간"
    if window == "7d":
        return "agy 주간"
    if window.startswith("7d:"):
        return f"agy 주간 · {window[3:]}"
    return f"agy {window}"


def parse(payload: dict, now: float) -> Reading:
    limits = []
    for window, s in (payload.get("limits") or {}).items():
        limits.append(Limit(f"agy:{window}", _label(window), s.get("pct"),
                            to_epoch(s.get("resets_at")), to_epoch(s.get("last_obs_ts"))))
    # 한도는 agy usage를 부를 때만 들어온다. 토큰이 들어오는 동안은 한도가 오래됐어도 유휴가 아니다
    observed = [t for t in (*(l.observed_at for l in limits), to_epoch(payload.get("last_activity_ts")))
                if t is not None]

    minute_tokens = None
    burn = payload.get("burn")
    if burn:
        series = burn.get("series") or {}
        values = [safe_int(i) + safe_int(o) for i, o in zip(series.get("input") or [], series.get("output") or [])]
        minute_tokens = Bins(int(burn["start_ts"]), 60, values)

    today = since = None
    t = payload.get("today")
    if t:
        today = Today(safe_int(t.get("input")), safe_int(t.get("output")), safe_int(t.get("cache_read")),
                      safe_int(t.get("cache_creation")), safe_int(t.get("requests")))
        since = to_epoch(t.get("since_ts"))

    return Reading("agy", max(observed) if observed else None, limits, minute_tokens, today, today_since=since)
