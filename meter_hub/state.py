"""러너들의 값을 화면 상태 하나로 합친다."""
import queue
import threading
import urllib.parse
import time
from dataclasses import asdict

from .config import Config
from .history import MinuteBuffer
from .model import local_midnight

STACKED = ("claude", "codex", "agy", "ghcp")       # 분당 토큰 차트에 쌓는 출처
TODAY_SOURCES = ("claude", "codex", "agy", "ghcp")    # 오늘 합계를 내는 출처
RATE_MINUTES = 5
NOTIFY_MIN_INTERVAL = 1.0


SOURCE_ORDER = ("claude", "codex", "agy", "ghcp", "azsql")   # W 배치 한도 전체의 출처 순서
SOURCE_NAMES = {"claude": "Claude", "codex": "Codex", "agy": "agy", "ghcp": "GHCP", "azsql": "Azure SQL"}


#: 설정의 키가 응답에 없을 때 대신 쓸 키. GHCP 2판은 무제한 좌석에서 ghcp:premium 대신 ghcp:month만 낸다.
#: 예전 기본 목록(ghcp:premium만)을 복사한 config.toml에서도 GHCP 줄이 보이게 한다
LIMIT_ALIASES = {"ghcp:premium": "ghcp:month"}

#: 다시 띄우기를 하지 않을 때(Supervisor 없음)의 launch 값. launcher.OFF와 같다
LAUNCH_OFF = {"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None}


def _limit_rows(keys: list[str], limits_by_key: dict, sources: dict) -> list[dict]:
    """설정 순서대로 한도 줄을 만든다. 값을 한 번도 받지 못한 채 끊긴 출처는 자리표시 줄로 남겨 끊긴 것이 보이게 한다."""
    rows, shown = [], set()
    for key in keys:
        alias = LIMIT_ALIASES.get(key)
        if key not in limits_by_key and alias in limits_by_key:
            key = alias
        if key in shown:
            continue
        if key in limits_by_key:
            rows.append(limits_by_key[key])
            shown.add(key)
            continue
        source, _, window = key.partition(":")
        status = sources.get(source)
        if status and status["state"] == "down" and status["observed_at"] is None:
            rows.append({"key": key, "label": f"{SOURCE_NAMES.get(source, source)} · {window}", "used_pct": None,
                         "resets_at": None, "observed_at": None, "source_state": "down", "reset_passed": False})
    return rows


def _all_limit_rows(limits_by_source: dict, sources: dict) -> list[dict]:
    """W 배치용 한도 전체. 출처 순서대로, 출처 안은 계측기가 낸 순서. 설정 목록을 따르지 않는다.

    값을 한 번도 받지 못한 채 끊긴 출처는 어떤 창을 내는지 모르므로 자리표시 줄 하나만 둔다.
    """
    rows = []
    for name in sorted(sources, key=lambda n: SOURCE_ORDER.index(n) if n in SOURCE_ORDER else len(SOURCE_ORDER)):
        if limits_by_source.get(name):
            rows.extend(limits_by_source[name])
        elif sources[name]["state"] == "down" and sources[name]["observed_at"] is None:
            rows.append({"key": f"{name}:", "label": SOURCE_NAMES.get(name, name), "used_pct": None,
                         "resets_at": None, "observed_at": None, "source_state": "down", "reset_passed": False})
    return rows


RECENT_SESSIONS = 5                 # 출처마다 허브 위젯에 넘기는 최근 세션 수


def _base_url(url: str) -> str | None:
    """계측기 출구 주소의 첫 화면(scheme://host:port/). 허브 위젯이 출처 칸을 누를 때 연다."""
    parts = urllib.parse.urlsplit(url or "")
    return f"{parts.scheme}://{parts.netloc}/" if parts.scheme and parts.netloc else None


def _rate(columns) -> int:
    """지금 분을 뺀 최근 RATE_MINUTES분의 평균(분당). 출처별 1분 배열들을 받는다."""
    summed = [sum(col) for col in zip(*columns)]
    recent = summed[-1 - RATE_MINUTES:-1]
    return int(sum(recent) / len(recent)) if recent else 0


def build_state(runners: dict, buffers: dict, config: Config, now: float, started_at: float,
                launch_status=None, buffers_all: dict | None = None) -> dict:
    """launch_status(name) -> dict: 출처별 다시 띄우기 상태(launcher.Supervisor.status). 없으면 모두 off."""
    disabled = {s.name for s in config.sources if not s.enabled}
    active = {name: r for name, r in runners.items() if name not in disabled}
    idle_after = {s.name: s.idle_after for s in config.sources}
    dashboards = {s.name: _base_url(s.url) for s in config.sources}

    sources, limits_by_key, limits_by_source, today_by_source = {}, {}, {}, {}
    cost_by_source = {}
    midnight = local_midnight(now)
    for name, runner in active.items():
        status, reading = runner.status(), runner.reading
        sources[name] = {"state": status.state, "failures": status.failures,
                         "last_success_at": status.last_success_at,
                         "observed_at": reading.observed_at if reading else None,
                         "launch": launch_status(name) if launch_status else dict(LAUNCH_OFF),
                         "dashboard": dashboards.get(name)}
        if reading is not None and isinstance(reading.extra.get("live"), dict):
            sources[name]["live"] = reading.extra["live"]          # Claude 세션 목록(허브 위젯 하단 띠)
        if reading is not None and isinstance(reading.extra.get("sessions"), list):
            sources[name]["sessions"] = reading.extra["sessions"][:RECENT_SESSIONS]   # Codex·GHCP 최근 세션
        if reading is None:
            continue
        for limit in reading.limits:
            # Claude는 토큰과 한도가 따로 들어온다. 출처가 연결됨이어도 한도가 오래됐으면 줄만 유휴로 두어
            # 「관측 n분 전」을 붙인다. Azure SQL의 as_of처럼 늦는 것이 정상인 지표 시각에는 적용하지 않는다
            old = name == "claude" and limit.observed_at is not None and now - limit.observed_at > idle_after[name]
            row = {**asdict(limit), "source_state": "idle" if status.state == "ok" and old else status.state,
                   "reset_passed": limit.reset_passed(now)}
            limits_by_key[limit.key] = row
            limits_by_source.setdefault(name, []).append(row)
        # 출처가 끊긴 채 자정을 넘기면 마지막 값은 어제 합계다. 오늘 합계에서 뺀다
        if reading.today is not None and (reading.today_since is None or reading.today_since >= midnight):
            today_by_source[name] = asdict(reading.today)
            if reading.cost_today_usd is not None:
                cost_by_source[name] = {"usd": reading.cost_today_usd, "basis": reading.cost_basis}

    # 오늘 합계가 일부만 담았는지: 값이 없는 출처(missing), 끊기기 전 값을 쓰는 출처(stale)
    today_sources = [n for n in TODAY_SOURCES if n in sources]
    missing = [n for n in today_sources if n not in today_by_source]
    stale = [n for n in today_sources if n in today_by_source and sources[n]["state"] == "down"]
    # API 환산 비용: 비용을 낸 출처의 합. 오늘 값은 있는데 비용이 없는 출처는 cost_missing에 적는다
    cost = round(sum(c["usd"] for c in cost_by_source.values()), 6) if cost_by_source else None
    cost_missing = [n for n in today_sources if n in today_by_source and n not in cost_by_source]
    cost_estimated = any(c.get("basis") == "estimated" for c in cost_by_source.values())
    rate_down = [n for n in STACKED if n in sources and sources[n]["state"] == "down"]

    series, start_ts = {}, None
    for name in STACKED:
        bins = (buffers.get(name) or MinuteBuffer()).series(int(now))
        series[name], start_ts = bins.values, bins.start_ts
    rate_now = _rate(series.values())
    # 캐시 포함 분당 토큰. 공통 출구로 받는 출처만 값이 있다
    rate_now_all = _rate([(buffers_all or {}).get(n, MinuteBuffer()).series(int(now)).values for n in STACKED])

    return {
        "now": now,
        "started_at": started_at,
        "layout": {"default": config.layout_default, "rotate_seconds": config.rotate_seconds},
        "sources": sources,
        "limits": _limit_rows(config.limits, limits_by_key, sources),
        "limits_all": _all_limit_rows(limits_by_source, sources),
        "minutes": {"start_ts": start_ts, "bin_seconds": 60, "series": series},
        "rate_now": rate_now,
        "rate_now_all": rate_now_all,
        "rate_down": rate_down,
        "today": {"by_source": today_by_source,
                  "tokens": sum(t["input"] + t["output"] for t in today_by_source.values()),
                  "requests": sum(t["requests"] for t in today_by_source.values()),
                  "cost_usd": cost, "cost_by_source": cost_by_source, "cost_missing": cost_missing,
                  "cost_estimated": cost_estimated, "missing": missing, "stale": stale},
    }


class Hub:
    def __init__(self, config: Config, runners: dict, clock=time.time):
        self.config, self.runners, self._clock = config, runners, clock
        self.supervisor = None             # launcher.Supervisor. serve가 붙인다
        self.started_at = clock()
        self.buffers = {name: MinuteBuffer() for name in STACKED}
        self.buffers_all = {name: MinuteBuffer() for name in STACKED}     # 캐시 포함
        self._subscribers: list[queue.Queue] = []
        self._lock = threading.Lock()
        self._merge_lock = threading.Lock()
        self._last_sent = float("-inf")

    def state(self) -> dict:
        return build_state(self.runners, self.buffers, self.config, self._clock(), self.started_at,
                           self.supervisor.status if self.supervisor else None, buffers_all=self.buffers_all)

    def subscribe(self) -> queue.Queue:
        q = queue.Queue(maxsize=16)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def notify(self) -> None:
        """러너 값이 바뀌었다. 버퍼에는 늘 병합하고, 구독자 알림은 1초에 한 번까지만 보낸다(넘친 알림은 버린다).

        Reading 읽기와 병합을 한 잠금 안에서 한다. 잠금 밖에서 읽으면 먼저 읽은 옛 값이 나중에 병합돼
        최신 분 값을 덮는다. 러너는 reading을 바꾼 뒤 notify를 부르므로, 잠금을 늦게 잡은 쪽이 늘 최신 값을 읽는다.
        """
        with self._merge_lock:
            for name in STACKED:
                runner = self.runners.get(name)
                reading = runner.reading if runner else None
                if reading is not None and reading.minute_tokens is not None:
                    self.buffers[name].merge(reading.minute_tokens)
                if reading is not None and reading.minute_tokens_all is not None:
                    self.buffers_all[name].merge(reading.minute_tokens_all)
        with self._lock:
            now = self._clock()
            if now - self._last_sent < NOTIFY_MIN_INTERVAL:
                return
            self._last_sent = now
            subscribers = list(self._subscribers)
        state = self.state()
        for q in subscribers:
            try:
                q.put_nowait(state)
            except queue.Full:
                pass                       # 느린 구독자. 다음 알림이나 5초 주기 재전송이 따라잡는다
