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

    def test_session_url_only_for_app_session_ids(self):
        self.assertEqual(widget_host.session_url("local_ab-12"), "claude://code/continue?session=local_ab-12")
        self.assertEqual(widget_host.session_url("local_x;rm"), "claude://")
        self.assertEqual(widget_host.session_url(None), "claude://")

    def test_open_session_posts_seen_only_to_local_base(self):
        from unittest import mock
        api = widget_host.Api(dict(widget_host.DEFAULTS), "http://127.0.0.1:4340")
        with mock.patch.object(widget_host.urllib.request, "urlopen") as urlopen, \
                mock.patch.object(widget_host.os, "startfile", create=True) as startfile:
            api.open_session("s 1", "local_abc", "http://127.0.0.1:4318/")
            api.open_session("s2", None, "https://example.com/")
        req = urlopen.call_args_list[0].args[0]
        self.assertEqual((req.full_url, req.get_method()), ("http://127.0.0.1:4318/api/sessions/s%201/seen", "POST"))
        self.assertEqual(urlopen.call_count, 1)                 # 바깥 주소로는 보내지 않는다
        self.assertEqual([c.args[0] for c in startfile.call_args_list],
                         ["claude://code/continue?session=local_abc", "claude://"])

    def test_open_link_only_for_known_app_session_links(self):
        from unittest import mock
        api = widget_host.Api(dict(widget_host.DEFAULTS), "http://127.0.0.1:4340")
        ok = ["codex://threads/01a27c61-984e-78f1-a361-061750291a64",
              "ghapp://sessions/1914a85b-380f-4812-9aad-235b6b642498"]
        bad = ["codex://threads/../settings", "ghapp://sessions/not-uuid", "https://example.com/",
               "ghapp://session/new?prompt=x", None]
        with mock.patch.object(widget_host.os, "startfile", create=True) as startfile:
            for link in ok + bad:
                api.open_link(link)
        self.assertEqual([c.args[0] for c in startfile.call_args_list], ok)


class ScaleTest(unittest.TestCase):
    def test_scale_is_clamped_and_saved(self):
        api = widget_host.Api(dict(widget_host.DEFAULTS), "http://127.0.0.1:4340")
        path = Path(tempfile.mkdtemp()) / "widget.json"
        orig = widget_host.STATE_PATH
        widget_host.STATE_PATH = path
        try:
            self.assertEqual([api.set_scale(v) for v in (0.3, 1.234, 5)], [0.5, 1.23, 2.0])
            self.assertEqual(widget_host.load_state(path)["scale"], 2.0)
            self.assertEqual(api.get_state()["scale"], 2.0)
        finally:
            widget_host.STATE_PATH = orig


class CaptureTest(unittest.TestCase):
    def test_capture_dir_is_windows_pictures_folder(self):
        import os
        if os.name != "nt":
            self.skipTest("Windows 알려진 폴더")
        pics = widget_host.pictures_dir()
        self.assertTrue(pics.is_absolute() and pics.is_dir(), pics)
        self.assertEqual(widget_host.capture_dir(), pics / "meter-hub")

    def test_capture_path_is_dated_png_under_folder(self):
        import time
        base = Path(tempfile.mkdtemp())
        t = time.mktime((2026, 12, 17, 13, 5, 9, 0, 0, -1))
        self.assertEqual(widget_host.capture_path(t, base), base / "meter-hub-20261217-130509.png")

    def test_dib_bytes_strip_bitmap_file_header(self):
        from PIL import Image
        img = Image.new("RGBA", (3, 2), (255, 0, 0, 128))
        data = widget_host.dib_bytes(img)
        self.assertEqual(int.from_bytes(data[0:4], "little"), 40)        # BITMAPINFOHEADER 크기
        self.assertEqual((int.from_bytes(data[4:8], "little"), int.from_bytes(data[8:12], "little")), (3, 2))


if __name__ == "__main__":
    unittest.main()
