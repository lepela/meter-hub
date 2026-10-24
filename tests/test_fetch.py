import itertools
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from meter_hub.fetch import FetchError, StreamTimeout, get_json, iter_sse

ROUTES = {
    "/ok": (200, "application/json", b'{"a": 1}'),
    "/500": (500, "application/json", b'{"error": "boom"}'),
    "/bad": (200, "application/json", b"{not json"),
    "/sse": (200, "text/event-stream", b'event: snapshot\ndata: {"n":1}\n\ndata: a\ndata: b\n\n'),
}
SILENT = threading.Event()


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/truncated":       # chunked 응답을 선언한 길이보다 짧게 보내고 끊는다
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"40\r\nevent: snapshot\n")
            self.wfile.flush()
            self.close_connection = True
            return
        if self.path == "/silent":          # 헤더만 보내고 데이터 없이 기다린다
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.flush()
            SILENT.wait(5)
            return
        code, ctype, body = ROUTES.get(self.path, (404, "text/plain", b"nf"))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class FetchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def url(self, path):
        return f"http://127.0.0.1:{self.server.server_address[1]}{path}"

    def test_get_json_ok(self):
        self.assertEqual(get_json(self.url("/ok")), {"a": 1})

    def test_get_json_500_raises(self):
        self.assertRaises(FetchError, get_json, self.url("/500"))

    def test_get_json_bad_json_raises(self):
        self.assertRaises(FetchError, get_json, self.url("/bad"))

    def test_get_json_refused_raises(self):
        self.assertRaises(FetchError, get_json, "http://127.0.0.1:1/x", 1)

    def test_iter_sse_yields_events(self):
        events = list(itertools.islice(iter_sse(self.url("/sse")), 2))
        self.assertEqual(events, [("snapshot", '{"n":1}'), ("message", "a\nb")])

    def test_iter_sse_idle_stream_raises_stream_timeout(self):
        try:
            self.assertRaises(StreamTimeout, lambda: next(iter_sse(self.url("/silent"), timeout=0.5)))
        finally:
            SILENT.set()

    def test_iter_sse_truncated_chunked_body_raises_fetch_error(self):
        with self.assertRaises(FetchError):
            list(iter_sse(self.url("/truncated"), timeout=5))

    def test_iter_sse_http_error_raises(self):
        self.assertRaises(FetchError, lambda: next(iter_sse(self.url("/500"))))


if __name__ == "__main__":
    unittest.main()
