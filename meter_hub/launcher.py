"""꺼진 계측기를 설정의 명령으로 다시 띄운다(스펙 §11). 띄우기만 하고 끝내거나 재시작하지 않는다."""
import os
import socket
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .config import Config, LaunchSpec

TICK_SECONDS = 5

# 콘솔 프로그램(python.exe)에 숨겨진 콘솔을 붙여, 계측기가 띄우는 콘솔 프로그램도 창이 뜨지 않게 한다.
# GUI 프로그램(pythonw.exe)에는 적용되지 않는다. DETACHED_PROCESS는 쓰지 않는다
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
# 허브가 작업 개체 안에서 돌 때 허브와 함께 계측기가 끝나지 않게 한다
BREAKAWAY = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
KEEP_LOGS = 5


def port_free(url: str) -> bool:
    """출구 주소의 포트에 잠깐 bind해 본다. listen·연결 요청은 하지 않는다.

    Windows에서는 다른 프로그램이 0.0.0.0에서 들어도 127.0.0.1 bind가 성공하고, 그 반대도 같다(2026-10-27 실측).
    그래서 두 주소에 모두 bind해 본다.
    """
    port = urlsplit(url).port or 80
    for host in ("127.0.0.1", "0.0.0.0"):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host, port))
        except OSError:
            return False
        finally:
            s.close()
    return True


def log_path_for(log_dir: Path, name: str, now: float) -> Path:
    return Path(log_dir) / f"{name}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}.log"


def prune_logs(log_dir: Path, name: str, keep: int = KEEP_LOGS) -> None:
    """출처마다 최근 keep개만 남긴다. 파일 이름의 시각 순이 곧 만든 순서다."""
    if not Path(log_dir).is_dir():
        return
    logs = sorted(Path(log_dir).glob(f"{name}-*.log"))
    for old in logs[:-keep] if keep else logs:
        try:
            old.unlink()
        except OSError:
            pass                           # 다른 프로세스가 잡고 있다. 다음 정리 때 지운다


def _refused(exc: OSError) -> bool:
    return isinstance(exc, PermissionError) or getattr(exc, "winerror", None) == 5


def spawn(spec: LaunchSpec, log_path: Path, popen=subprocess.Popen):
    """spec.command를 셸 없이 분리 실행한다. 표준 출력·오류는 log_path 한 파일로 보낸다."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "ab") as log:
        kw: dict = dict(cwd=spec.cwd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, close_fds=True)
        try:
            return popen(spec.command, creationflags=FLAGS | BREAKAWAY, **kw)
        except OSError as exc:
            if not BREAKAWAY or not _refused(exc):
                raise
        return popen(spec.command, creationflags=FLAGS, **kw)    # 작업 개체가 이탈을 허락하지 않는다


def default_log_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "meter-hub" / "launch"


def _log(message: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}", flush=True)


@dataclass
class _Track:
    """출처 하나의 다시 띄우기 기록."""
    state: str = "waiting"           # waiting | starting | port_busy | stopped
    down_since: float | None = None
    attempts: int = 0                # 연달아 실패한 횟수
    last_failure_at: float | None = None
    launched_at: float | None = None # 띄우고 응답을 기다리는 동안만 값이 있다
    last_launch_at: float | None = None
    last_error: str | None = None
    proc: object | None = None       # 허브가 마지막으로 띄운 프로세스. 끝내지 않고 살아 있는지만 본다


OFF = {"state": "off", "attempts": 0, "last_launch_at": None, "last_error": None}


class Supervisor:
    """TICK_SECONDS마다 러너 상태를 보고 스펙 §11의 조건을 채운 출처를 띄운다."""

    def __init__(self, config: Config, runners: dict, clock=time.time, spawn=spawn, port_free=port_free, log=_log):
        self.settings = config.launch
        self.runners = runners
        self._clock, self._spawn, self._port_free, self._log = clock, spawn, port_free, log
        self.log_dir = self.settings.log_dir or default_log_dir()
        self.started_at = clock()
        self.sources = {s.name: s for s in config.sources
                        if self.settings.enabled and s.enabled and s.launch and s.launch.enabled and s.name in runners}
        self._tracks = {name: _Track() for name in self.sources}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def status(self, name: str) -> dict:
        with self._lock:
            t = self._tracks.get(name)
            if t is None:
                return dict(OFF)
            return {"state": t.state, "attempts": t.attempts, "last_launch_at": t.last_launch_at,
                    "last_error": t.last_error}

    def tick(self) -> None:
        for name in self.sources:
            try:
                state = self.runners[name].status().state
                with self._lock:
                    self._decide(name, self._tracks[name], state, self._clock())
            except Exception as exc:      # 한 출처의 오류가 다른 출처의 판정을 막지 않게 한다
                self._log(f"launch {name}: 판정 오류 {exc!r}")

    def _decide(self, name: str, t: _Track, state: str, now: float) -> None:
        s = self.settings
        if state != "down":
            if t.launched_at is not None or t.attempts:
                self._log(f"launch {name}: 회복")
            t.state, t.down_since, t.attempts, t.last_failure_at, t.launched_at = "waiting", None, 0, None, None
            return
        if t.down_since is None:
            t.down_since = now
        if t.launched_at is not None:
            code = t.proc.poll()
            if code is not None:
                self._fail(name, t, now, f"프로세스가 끝났습니다(종료 코드 {code})")
            elif now - t.launched_at >= s.start_timeout_seconds:
                self._fail(name, t, now, f"{s.start_timeout_seconds:g}초 안에 응답하지 않았습니다")
            return
        if t.attempts >= s.max_attempts:
            t.state = "stopped"
            return
        t.state = "waiting"
        if (now - self.started_at < s.startup_grace_seconds or now - t.down_since < s.down_for_seconds
                or (t.last_failure_at is not None and now - t.last_failure_at < s.retry_seconds)
                or (t.proc is not None and t.proc.poll() is None)):
            return
        if not self._port_free(self.sources[name].url):
            t.state = "port_busy"
            return
        spec: LaunchSpec = self.sources[name].launch
        try:
            prune_logs(self.log_dir, name, keep=KEEP_LOGS - 1)
            t.proc = self._spawn(spec, log_path_for(self.log_dir, name, now))
        except OSError as exc:
            self._fail(name, t, now, f"띄우지 못했습니다: {exc}")
            return
        t.state, t.launched_at, t.last_launch_at = "starting", now, now
        self._log(f"launch {name}: pid={getattr(t.proc, 'pid', '?')} {' '.join(spec.command)}")

    def _fail(self, name: str, t: _Track, now: float, error: str) -> None:
        t.attempts += 1
        t.last_failure_at, t.launched_at, t.last_error = now, None, error
        t.state = "stopped" if t.attempts >= self.settings.max_attempts else "waiting"
        self._log(f"launch {name}: 실패 {t.attempts}/{self.settings.max_attempts} — {error}"
                  + (" · 다시 띄우기를 멈춥니다" if t.state == "stopped" else ""))

    def _loop(self) -> None:
        while not self._stop.wait(TICK_SECONDS):
            try:
                self.tick()
            except Exception as exc:
                self._log(f"launch: 판정 오류 {exc!r}")

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="launch-supervisor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
