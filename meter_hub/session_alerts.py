"""허브 트레이 아이콘의 Claude 세션 배지·툴팁과, 숨긴 허브 위젯을 띄울지 정하는 규칙.

허브 상태의 sources.claude.live(usage-monitor 공통 출구의 extra.live)를 읽는다. 창·트레이와 떨어진 순수 로직이다.
usage-monitor 트레이가 하던 일을 허브가 맡는다(2026-12-17). 그 코드를 복사하지 않고 같은 규칙으로 새로 쓴다.
"""

ATTENTION = ("waiting", "decision", "error")          # 배지에 세는 상태(확인 안 한 것만)
WAKE = ("waiting", "decision")                        # 새로 생기면 숨긴 위젯을 띄우는 상태
TOOLTIP_ORDER = (("waiting", "대기"), ("decision", "결정"), ("error", "오류"), ("done", "완료"),
                 ("working", "작업 중"))


def badge(live) -> str:
    """배지 글자. 확인 안 한 대기·결정·오류 개수(10 이상은 「9+」), 없으면 ""."""
    unseen = (live or {}).get("unseen") or {}
    n = sum(int(unseen.get(st) or 0) for st in ATTENTION)
    return "" if n <= 0 else "9+" if n > 9 else str(n)


def tooltip(live) -> str:
    """「Meter Hub · 대기 1 · 완료 3」. 0인 상태는 뺀다."""
    counts = (live or {}).get("counts") or {}
    parts = [f"{label} {counts[st]}" for st, label in TOOLTIP_ORDER if counts.get(st)]
    return " · ".join(["Meter Hub", *parts])


class WakeTracker:
    """상태가 올 때마다, 확인 안 한 대기·결정 필요가 새로 생겼는지 본다. 첫 상태는 기억만 한다."""

    def __init__(self):
        self.started = False
        self.known = set()

    def update(self, items) -> bool:
        keys = {(i.get("session_id"), i.get("state"), i.get("state_ts")): i for i in items or []}
        if not self.started:
            self.started, self.known = True, set(keys)
            return False
        wake = any(k not in self.known and not i.get("seen") and i.get("state") in WAKE for k, i in keys.items())
        self.known = set(keys)                        # 지금 보이는 것만 기억한다(오래 켜 둬도 늘지 않게)
        return wake
