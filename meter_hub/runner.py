"""출처 하나를 읽어 최신 Reading과 신선도를 들고 있는 러너."""
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import fetch
from .model import Reading
from .sources import PARSERS, parser_for

DOWN_AFTER_FAILURES = 3
SSE_RETRY_SECONDS = 5


@dataclass
class SourceStatus:
    state: str                     # "ok" | "idle" | "down"
    failures: int                  # 연속 실패 횟수
    last_success_at: float | None
    last_error: str | None


class SourceRunner:
    def __init__(self, name: str, url: str, sse_url: str | None, poll_seconds: float, idle_after: float,
                 on_change: Callable[[], None], get_json=fetch.get_json, iter_sse=fetch.iter_sse,
                 clock=time.time):
        self.name = name
        self.url, self.sse_url = url, sse_url
        self.poll_seconds, self.idle_after = poll_seconds, idle_after
        self._on_change, self._get_json, self._iter_sse, self._clock = on_change, get_json, iter_sse, clock
        self._parse = parser_for(name)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.reading: Reading | None = None
        self._failures = 0
        self._last_success: float | None = None
        self._last_error: str | None = None

    def _accept(self, payload: dict) -> None:
        reading = self._parse(payload, self._clock())
        with self._lock:
            self.reading = reading
            self._failures, self._last_success, self._last_error = 0, self._clock(), None
        self._on_change()

    def _fail(self, exc: Exception) -> None:
        with self._lock:
            self._failures += 1
            self._last_error = str(exc)
        self._on_change()

    def poll_once(self) -> None:
        try:
            self._accept(self._get_json(self.url))
        except Exception as exc:          # 출구 오류·어댑터 오류 모두 실패로 센다
            self._fail(exc)

    def handle_event(self, data: str) -> None:
        try:
            self._accept(json.loads(data))
        except Exception as exc:
            self._fail(exc)

    def status(self) -> SourceStatus:
        with self._lock:
            failures, reading = self._failures, self.reading
            last_success, last_error = self._last_success, self._last_error
        if failures >= DOWN_AFTER_FAILURES:
            state = "down"
        elif reading is None:
            state = "idle"                # 첫 성공 전
        elif reading.observed_at is not None and self._clock() - reading.observed_at > self.idle_after:
            state = "idle"
        else:
            state = "ok"
        return SourceStatus(state, failures, last_success, last_error)

    def _loop(self) -> None:
        while not self._stop.is_set():
            if not self.sse_url:
                self.poll_once()
                self._stop.wait(self.poll_seconds)
                continue
            try:
                for event, data in self._iter_sse(self.sse_url):
                    if event in ("snapshot", "message", "outlet"):
                        self.handle_event(data)
                    if self._stop.is_set():
                        break
            except fetch.StreamTimeout:
                continue                  # 데이터가 없을 뿐이다. 실패로 세지 않고 다시 연결한다
            except Exception as exc:      # 예상하지 못한 예외도 스레드를 끝내지 않고 실패로 센다
                self._fail(exc)
            self.poll_once()              # 연결이 끊겼다. 한 번 읽어 값을 잇고 잠시 뒤 다시 연결한다
            self._stop.wait(SSE_RETRY_SECONDS)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name=f"runner-{self.name}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()


class FixtureRunner:
    """화면 개발용. 고정 데이터 파일을 한 번 읽고 늘 ok다. 파일이 없으면 down."""

    def __init__(self, name: str, path: Path, clock=time.time):
        self.name = name
        self.reading: Reading | None = None
        if Path(path).is_file():
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
            self.reading = parser_for(name)(payload, clock())

    def status(self) -> SourceStatus:
        if self.reading is None:
            return SourceStatus("down", DOWN_AFTER_FAILURES, None, "고정 데이터 없음")
        return SourceStatus("ok", 0, None, None)

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass
