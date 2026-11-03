"""usage-monitor `/api/snapshot` → Reading."""
from ..model import Bins, Limit, Reading, Today, safe_int, to_epoch


def _label(window: str) -> str:
    if window == "5h":
        return "Claude 5시간"
    if window == "7d":
        return "Claude 주간"
    if window.startswith("7d:"):
        return f"Claude 주간 · {window[3:]}"
    return f"Claude {window}"


def parse(payload: dict, now: float) -> Reading:
    limits = []
    for window, s in (payload.get("limits") or {}).items():
        limits.append(Limit(f"claude:{window}", _label(window), s.get("pct"),
                            to_epoch(s.get("resets_at")), to_epoch(s.get("last_obs_ts"))))
    # Desktop 세션의 한도는 get_usage 호출 때만 들어온다. 토큰이 들어오는 동안은 한도가 오래됐어도 유휴가 아니다
    observed = [t for t in (*(l.observed_at for l in limits), to_epoch(payload.get("last_activity_ts")))
                if t is not None]

    minute_tokens = None
    burn = payload.get("burn")
    if burn:
        series = burn.get("series") or {}
        values = [safe_int(i) + safe_int(o) for i, o in zip(series.get("input") or [], series.get("output") or [])]
        minute_tokens = Bins(int(burn["start_ts"]), 60, values)

    today = cost = since = None
    t = payload.get("today")
    if t:
        today = Today(safe_int(t.get("input")), safe_int(t.get("output")), safe_int(t.get("cache_read")),
                      safe_int(t.get("cache_creation")), safe_int(t.get("requests")))
        cost = safe_int(t.get("cost_micros_est")) / 1_000_000
        since = to_epoch(t.get("since_ts"))

    return Reading("claude", max(observed) if observed else None, limits, minute_tokens, today, cost,
                   today_since=since)
