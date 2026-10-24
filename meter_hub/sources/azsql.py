"""azsql-meter `/api/state` → Reading.

출구는 남은 %를 준다. 화면은 쓴 %로 통일하므로 100에서 뺀다.
값의 시각은 DB별 as_of(지표 시각)다. stale은 조회 실패로 이전 값을 다시 쓴다는 뜻이고 시간 경과와 무관하다.
"""
from ..model import Limit, Reading, to_epoch


def parse(payload: dict, now: float) -> Reading:
    limits = []
    for db in payload.get("databases") or []:
        remaining = db.get("remaining_pct")
        used = round(100 - remaining, 2) if isinstance(remaining, (int, float)) else None
        limits.append(Limit(f"azsql:{db.get('key')}", f"Azure SQL {db.get('label') or db.get('key')}", used,
                            to_epoch(db.get("reset_at")), to_epoch(db.get("as_of"))))
    return Reading("azsql", to_epoch(payload.get("polled_at")), limits)
