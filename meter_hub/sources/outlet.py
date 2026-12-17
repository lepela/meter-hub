"""계측기 공통 출구(meter-outlet/1) → Reading. 형식은 docs/contracts/meter-outlet.md.

출처 이름(키 앞부분)은 설정의 출처 이름을 쓴다. 응답의 source가 달라도 화면 키는 설정을 따른다.
"""
from ..model import Bins, Limit, Reading, Today, safe_int, to_epoch

SCHEMA = "meter-outlet/1"


def _limit(name: str, source_label: str, item: dict) -> Limit:
    label = f"{source_label} {item.get('label') or item.get('id')}".strip()
    forecast = item.get("forecast") if isinstance(item.get("forecast"), dict) else {}
    return Limit(f"{name}:{item.get('id')}", label, item.get("used_pct"), to_epoch(item.get("resets_at")),
                 to_epoch(item.get("observed_at")), unlimited=bool(item.get("unlimited")),
                 exhaust_at=to_epoch(forecast.get("exhaust_at")))


def parse(payload: dict, now: float, name: str | None = None) -> Reading:
    name = name or payload.get("source") or "unknown"
    source_label = payload.get("label") or name
    limits = [_limit(name, source_label, item) for item in payload.get("limits") or []]

    minute_tokens = minute_all = None
    m = payload.get("minutes")
    if m:
        s = m.get("series") or {}
        step = int(m.get("bucket_seconds", 60))
        values = [safe_int(i) + safe_int(o) for i, o in zip(s.get("input") or [], s.get("output") or [])]
        minute_tokens = Bins(int(m["start_ts"]), step, values)
        reads, writes = s.get("cache_read") or [], s.get("cache_write") or []
        minute_all = Bins(int(m["start_ts"]), step, [v + safe_int(reads[i] if i < len(reads) else 0)
                                                     + safe_int(writes[i] if i < len(writes) else 0)
                                                     for i, v in enumerate(values)])

    today = cost = since = basis = None
    t = payload.get("today")
    if t:
        tok = t.get("tokens") or {}
        today = Today(safe_int(tok.get("input")), safe_int(tok.get("output")), safe_int(tok.get("cache_read")),
                      safe_int(tok.get("cache_write")), safe_int(t.get("requests")))
        usd = t.get("api_usd") or {}
        cost = usd.get("value") if isinstance(usd.get("value"), (int, float)) else None
        basis = usd.get("basis") if cost is not None else None
        since = to_epoch(t.get("since_ts"))

    observed = to_epoch(payload.get("last_activity_at")) or to_epoch(payload.get("updated_at")) or now
    extra = payload.get("extra") if isinstance(payload.get("extra"), dict) else {}
    return Reading(name, observed, limits, minute_tokens, today, cost, today_since=since, cost_basis=basis, extra=extra,
                   minute_tokens_all=minute_all)
