import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from meter_hub.config import load_config
from meter_hub.fetch import get_json, iter_sse
from meter_hub.runner import FixtureRunner
from meter_hub.server import make_server
from meter_hub.state import Hub

FIXTURES = Path(__file__).parent / "fixtures"


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        captured = json.loads((FIXTURES / "_meta.json").read_text(encoding="utf-8"))["captured_at"]
        runners = {n: FixtureRunner(n, FIXTURES / f"{n}.json", clock=lambda: captured)
                   for n in ("claude", "codex", "agy", "azsql")}
        cls.hub = Hub(load_config(None), runners)
        cls.server = make_server(cls.hub, 0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def url(self, path):
        return f"http://127.0.0.1:{self.server.server_address[1]}{path}"

    def status(self, path):
        try:
            with urllib.request.urlopen(self.url(path), timeout=5) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            return exc.code

    def test_api_state_returns_json(self):
        state = get_json(self.url("/api/state"))
        self.assertIn("limits", state)
        self.assertEqual(sorted(state["sources"]), ["agy", "azsql", "claude", "codex"])

    def test_stream_sends_state_first(self):
        event, data = next(iter_sse(self.url("/stream"), timeout=5))
        self.assertEqual(event, "state")
        self.assertIn("now", json.loads(data))

    def test_index_served(self):
        self.assertEqual(self.status("/"), 200)

    def test_static_path_traversal_is_404(self):
        self.assertEqual(self.status("/static/../server.py"), 404)
        self.assertEqual(self.status("/static/%2e%2e/server.py"), 404)

    def test_hub_widget_page_served(self):
        self.assertEqual(self.status("/widget"), 200)
        self.assertEqual(self.status("/static/hub-widget.js"), 200)
        self.assertEqual(self.status("/static/hub-widget-lib.js"), 200)
        for name in ("claude", "codex", "agy", "ghcp"):
            self.assertEqual(self.status(f"/static/icon-{name}.svg"), 200, name)

    def test_wall_page_served(self):
        self.assertEqual(self.status("/wall"), 200)
        self.assertEqual(self.status("/wall?scale=90&pos=bc&layout=a"), 200)

    def test_unknown_path_is_404(self):
        self.assertEqual(self.status("/nope"), 404)

    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")


class SingleHubTest(unittest.TestCase):
    def test_second_hub_on_same_port_is_refused(self):
        """Windows에서 SO_REUSEADDR을 쓰면 둘째 허브도 같은 포트를 잡아 Supervisor가 둘 돈다(M6 리뷰 #1, 실측)."""
        hub = Hub(load_config(None), {})
        first = make_server(hub, 0)
        try:
            with self.assertRaises(OSError):
                make_server(hub, first.server_address[1]).server_close()
        finally:
            first.server_close()


if __name__ == "__main__":
    unittest.main()
