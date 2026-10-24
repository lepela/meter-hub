"""usage_monitor_codex `/api/snapshot` → Reading.

Codex의 input_tokens는 cached_input_tokens를 포함한다. 캐시 제외 입력은 둘의 차이다.
"""
from ..model import Bins, Limit, Reading, Today, local_midnight, safe_int, to_epoch

WINDOW_LABELS = {300: "Codex 5시간", 10080: "Codex 주간"}


def _col(series: dict, key: str, i: int) -> int:
    values = series.get(key) or []
    return safe_int(values[i]) if i < len(values) else 0


def _uncached_input(series: dict, i: int) -> int:
    return max(0, _col(series, "input_tokens", i) - _col(series, "cached_input_tokens", i))


def parse(payload: dict, now: float) -> Reading:
    limits = []
    for item in payload.get("limits") or []:
        minutes = item.get("window_minutes")
        label = WINDOW_LABELS.get(minutes, f"Codex {minutes}분")
        limits.append(Limit(f"codex:{item.get('slot')}", label, item.get("used_percent"),
                            to_epoch(item.get("resets_at")), to_epoch(item.get("observed_at"))))

    periods = payload.get("timeseries_by_period") or {}

    minute_tokens = None
    hour = periods.get("1h")
    if hour:
        s = hour.get("series") or {}
        n = len(s.get("output_tokens") or [])
        minute_tokens = Bins(int(hour["start_ts"]), int(hour.get("bucket_seconds", 60)),
                             [_uncached_input(s, i) + _col(s, "output_tokens", i) for i in range(n)])

    today = None
    day = periods.get("24h")
    if day:
        s = day.get("series") or {}
        counts = day.get("response_counts") or []
        start, step = int(day["start_ts"]), int(day.get("bucket_seconds", 900))
        midnight = local_midnight(now)
        idx = [i for i in range(len(s.get("output_tokens") or [])) if start + i * step >= midnight]
        today = Today(sum(_uncached_input(s, i) for i in idx),
                      sum(_col(s, "output_tokens", i) for i in idx),
                      sum(_col(s, "cached_input_tokens", i) for i in idx),
                      sum(_col(s, "cache_write_input_tokens", i) for i in idx),
                      sum(safe_int(counts[i]) for i in idx if i < len(counts)))

    account = payload.get("account") or {}
    observed = to_epoch(account.get("observed_at")) or to_epoch(payload.get("updated_at"))
    return Reading("codex", observed, limits, minute_tokens, today,
                   today_since=local_midnight(now) if today is not None else None)
