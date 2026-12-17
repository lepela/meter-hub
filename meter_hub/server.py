"""허브 HTTP 서버. 127.0.0.1에만 연다.

GET /             화면(web/index.html)
GET /wall         배경화면판(web/wall.html). 인자 scale·pos·pad·layout은 화면 JS가 읽는다
GET /static/<f>   web/ 안의 파일
GET /api/state    현재 상태 JSON
GET /stream       SSE. 연결 즉시 상태 한 번, 이후 변경마다, 변경이 없어도 5초마다
"""
import json
import os
import queue
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .state import Hub

WEB_DIR = Path(__file__).resolve().parent / "web"
RESEND_SECONDS = 5
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}


def _dumps(state: dict) -> str:
    return json.dumps(state, ensure_ascii=False, separators=(",", ":"))


class _Handler(BaseHTTPRequestHandler):
    server: "HubServer"

    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if path in ("/", "/index.html"):
            return self._file(WEB_DIR / "index.html")
        if path == "/wall":
            return self._file(WEB_DIR / "wall.html")
        if path == "/widget":
            return self._file(WEB_DIR / "hub-widget.html")
        if path.startswith("/static/"):
            target = (WEB_DIR / path[len("/static/"):]).resolve()
            if target.parent != WEB_DIR:          # web/ 밖이나 하위 폴더는 내지 않는다
                return self._send(404, "text/plain; charset=utf-8", b"not found")
            return self._file(target)
        if path == "/api/state":
            return self._send(200, "application/json; charset=utf-8", _dumps(self.server.hub.state()).encode("utf-8"))
        if path == "/stream":
            return self._stream()
        self._send(404, "text/plain; charset=utf-8", b"not found")

    def _file(self, target: Path):
        if not target.is_file():
            return self._send(404, "text/plain; charset=utf-8", b"not found")
        self._send(200, CONTENT_TYPES.get(target.suffix, "application/octet-stream"), target.read_bytes())

    def _send(self, code: int, content_type: str, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _stream(self):
        hub = self.server.hub
        q = hub.subscribe()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            state = hub.state()
            while True:
                self.wfile.write(f"event: state\ndata: {_dumps(state)}\n\n".encode("utf-8"))
                self.wfile.flush()
                try:
                    state = q.get(timeout=RESEND_SECONDS)
                except queue.Empty:
                    state = hub.state()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        finally:
            hub.unsubscribe(q)

    def log_message(self, format, *args):
        pass


class HubServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows의 SO_REUSEADDR은 이미 듣고 있는 포트에도 bind를 허락한다. 그러면 허브가 둘 뜨고 다시 띄우기도 둘 돈다.
    # Windows에서는 끈다. 닫힌 연결의 TIME_WAIT는 Windows에서 bind를 막지 않는다
    allow_reuse_address = os.name != "nt"

    def __init__(self, hub: Hub, port: int):
        super().__init__(("127.0.0.1", port), _Handler)
        self.hub = hub


def make_server(hub: Hub, port: int) -> HubServer:
    return HubServer(hub, port)
