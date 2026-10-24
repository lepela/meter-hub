"""계측기 출구를 GET으로 읽는다. 다른 메서드는 쓰지 않는다."""
import http.client
import json
import socket
import urllib.error
import urllib.request
from typing import Iterator

# 계측기는 모두 127.0.0.1이다. 환경 변수의 프록시 설정을 타지 않게 한다
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class FetchError(Exception):
    pass


class StreamTimeout(FetchError):
    """SSE 연결에서 시간 안에 데이터가 오지 않았다. 실패가 아니라 재연결 신호다."""


def _open(url: str, timeout: float):
    try:
        return _OPENER.open(urllib.request.Request(url, method="GET"), timeout=timeout)
    except urllib.error.HTTPError as exc:
        raise FetchError(f"HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise FetchError(str(exc)) from exc


def get_json(url: str, timeout: float = 10) -> dict:
    with _open(url, timeout) as resp:
        try:
            return json.loads(resp.read().decode("utf-8"))
        except (OSError, ValueError) as exc:
            raise FetchError(f"응답을 읽지 못함: {exc}") from exc


def iter_sse(url: str, timeout: float = 90) -> Iterator[tuple[str, str]]:
    """(event, data)를 낸다. 빈 줄로 끝나는 블록 하나가 이벤트 하나다."""
    resp = _open(url, timeout)
    event, data = "message", []
    try:
        while True:
            try:
                raw = resp.readline()
            except (socket.timeout, TimeoutError) as exc:
                raise StreamTimeout("SSE 대기 시간 초과") from exc
            except (OSError, http.client.HTTPException) as exc:   # IncompleteRead는 OSError가 아니다
                raise FetchError(f"SSE 전송 중단: {exc!r}") from exc
            if not raw:
                return
            line = raw.decode("utf-8").rstrip("\r\n")
            if not line:
                if data:
                    yield event, "\n".join(data)
                event, data = "message", []
            elif line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip(" "))
    finally:
        resp.close()
