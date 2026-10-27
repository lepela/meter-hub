"""꺼진 계측기를 설정의 명령으로 다시 띄운다(스펙 §11). 띄우기만 하고 끝내거나 재시작하지 않는다."""
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

from .config import LaunchSpec

# 숨겨진 콘솔을 붙여 계측기가 띄우는 콘솔 프로그램도 창이 뜨지 않게 한다. DETACHED_PROCESS는 쓰지 않는다
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
# 허브가 작업 개체 안에서 돌 때 허브와 함께 계측기가 끝나지 않게 한다
BREAKAWAY = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
KEEP_LOGS = 5


def port_free(url: str) -> bool:
    """출구 주소의 포트를 127.0.0.1에 잠깐 bind해 본다. 연결 요청은 보내지 않는다."""
    port = urlsplit(url).port or 80
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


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
