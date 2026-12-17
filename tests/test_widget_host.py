import tempfile
import unittest
from pathlib import Path

from meter_hub import widget_host


class WidgetStateTest(unittest.TestCase):
    def test_keep_inside_pulls_window_back_onto_work_area(self):
        self.assertEqual(widget_host.keep_inside(1900, 1000, 480, 600, (0, 0, 1920, 1040)), (1440, 440))
        self.assertEqual(widget_host.keep_inside(-50, 10, 480, 600, (0, 0, 1920, 1040)), (0, 10))
        self.assertEqual(widget_host.keep_inside(0, 0, 3000, 2000, (0, 0, 1920, 1040)), (0, 0))

    def test_opacity_is_clamped(self):
        self.assertEqual([widget_host.clamp_opacity(v) for v in (10, 55, 150)], [30, 55, 100])

    def test_state_round_trip_and_defaults(self):
        path = Path(tempfile.mkdtemp()) / "widget.json"
        self.assertEqual(widget_host.load_state(path), widget_host.DEFAULTS)
        widget_host.save_state({**widget_host.DEFAULTS, "size": "l", "opacity": 70}, path)
        self.assertEqual((widget_host.load_state(path)["size"], widget_host.load_state(path)["opacity"]), ("l", 70))
        self.assertEqual([p.name for p in path.parent.iterdir()], ["widget.json"])     # 임시 파일이 남지 않는다
        path.write_text("{깨진", encoding="utf-8")
        self.assertEqual(widget_host.load_state(path), widget_host.DEFAULTS)

    def test_open_url_only_opens_local_meter_pages(self):
        opened = []
        api = widget_host.Api(dict(widget_host.DEFAULTS), "http://127.0.0.1:4340")
        orig = widget_host.webbrowser.open
        widget_host.webbrowser.open = opened.append
        try:
            api.open_url("http://127.0.0.1:8766/")
            api.open_url("https://example.com/")
            api.open_url(None)
        finally:
            widget_host.webbrowser.open = orig
        self.assertEqual(opened, ["http://127.0.0.1:8766/"])


if __name__ == "__main__":
    unittest.main()
