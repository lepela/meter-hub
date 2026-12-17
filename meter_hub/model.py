"""출처 어댑터가 내는 공통 형식과 보조 함수."""
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime


@dataclass
class Limit:
    key: str                  # "claude:5h", "codex:5h", "agy:5h", "azsql:prod"
    label: str
    used_pct: float | None    # 0~100
    resets_at: float | None   # epoch 초
    observed_at: float | None
    unlimited: bool = False   # 한도가 없는 좌석(GHCP). 화면은 % 대신 「무제한」
    exhaust_at: float | None = None   # 지금 속도로 다 쓰는 예상 시각(공통 출구의 forecast). 리셋보다 빠른지는 화면이 본다

    def reset_passed(self, now: float) -> bool:
        return self.resets_at is not None and self.resets_at < now


@dataclass
class Today:
    input: int
    output: int
    cache_read: int
    cache_write: int
    requests: int


@dataclass
class Bins:
    start_ts: int
    bin_seconds: int
    values: list[int]


@dataclass
class Reading:
    source: str
    observed_at: float | None = None          # 데이터 자체의 최신 시각
    limits: list[Limit] = field(default_factory=list)
    minute_tokens: Bins | None = None         # 1분 구간, 캐시 제외 입력+출력
    today: Today | None = None
    cost_today_usd: float | None = None
    today_since: float | None = None          # today 합계가 시작하는 그날 0시(epoch 초)
    cost_basis: str | None = None             # API 환산 비용의 근거: reported(도구 기록) · estimated(단가 계산)
    extra: dict = field(default_factory=dict)  # 공통 출구의 계측기 고유 값. 허브 위젯이 Claude 세션 목록(live)을 쓴다
    minute_tokens_all: Bins | None = None     # 1분 구간, 캐시 포함(입력+출력+캐시 읽기+캐시 쓰기). 공통 출구만 준다

    def to_dict(self) -> dict:
        return asdict(self)


def to_epoch(value) -> float | None:
    """epoch 초·밀리초 숫자나 ISO 8601 문자열을 epoch 초로 바꾼다. 못 바꾸면 None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value / 1000 if value >= 1e12 else float(value)
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            return datetime.fromisoformat(text).timestamp()
        except ValueError:
            return None
    return None


def safe_int(value) -> int:
    """None·음수·숫자가 아닌 값은 0으로 본다."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return max(0, int(value))


def local_midnight(now: float) -> float:
    lt = time.localtime(now)
    try:
        return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    except (OverflowError, OSError):     # Windows mktime은 1970-01-01 이전(음수 epoch)을 처리하지 못한다
        return now - (lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
