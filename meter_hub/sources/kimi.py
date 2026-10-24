"""usage_monitor_kimi `/api/data` → Reading.

쿼터 비율은 0~1, series·window5h의 시각은 밀리초다. 분 단위 토큰은 출구에 없다.
"""
import time

from ..model import Bins, Limit, Reading, Today, local_midnight, safe_int, to_epoch

WINDOW_LABELS = {"limit5h": "Kimi 5시간", "limit7d": "Kimi 7일",
                 "monthTotal": "Kimi 월 전체", "monthCode": "Kimi 월 코드"}


def parse(payload: dict, now: float) -> Reading:
    limits, observed = [], []
    for name, w in ((payload.get("quota") or {}).get("windows") or {}).items():
        series = w.get("series") or []
        if not series:
            continue
        ts, ratio = series[-1]
        seen = to_epoch(ts)
        observed.append(seen)
        pct = round(ratio * 100, 2) if isinstance(ratio, (int, float)) else None
        limits.append(Limit(f"kimi:{name}", WINDOW_LABELS.get(name, f"Kimi {name}"), pct,
                            to_epoch(w.get("reset_at")), seen))

    request_bins = None
    w5 = payload.get("window5h")
    if w5:
        request_bins = Bins(int(w5["start"]) // 1000, int(w5["bin_ms"]) // 1000,
                            [sum(safe_int(v) for v in b.values()) for b in w5.get("bins") or []])

    today = Today(0, 0, 0, 0, 0)
    date = time.strftime("%Y-%m-%d", time.localtime(now))
    for row in payload.get("daily") or []:
        if row.get("date") == date:
            today = Today(safe_int(row.get("input_other")), safe_int(row.get("output")),
                          safe_int(row.get("cache_read")), safe_int(row.get("cache_creation")),
                          safe_int(row.get("count")))

    seen = [t for t in observed if t is not None]
    return Reading("kimi", max(seen) if seen else None, limits, None, today, None, request_bins,
                   today_since=local_midnight(now))
