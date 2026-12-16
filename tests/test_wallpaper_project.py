import json
import unittest
from pathlib import Path

SHELL = Path(__file__).resolve().parents[1] / "wallpaper" / "meter-hub"


class WallpaperProjectTest(unittest.TestCase):
    def setUp(self):
        self.project = json.loads((SHELL / "project.json").read_text(encoding="utf-8"))
        self.props = self.project["general"]["properties"]

    def test_web_wallpaper_points_to_index(self):
        self.assertEqual((self.project["type"], self.project["file"]), ("web", "index.html"))
        self.assertTrue((SHELL / "index.html").is_file())

    def test_defaults(self):
        p = self.props
        self.assertEqual((p["scale"]["value"], p["scale"]["min"], p["scale"]["max"]), (90, 30, 100))
        self.assertEqual(p["position"]["value"], "bc")
        self.assertEqual(sorted(o["value"] for o in p["position"]["options"]),
                         sorted(["tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br"]))
        self.assertEqual([o["value"] for o in p["layout"]["options"]], ["a", "b", "c", "w"])
        self.assertEqual(p["layout"]["value"], "w")
        self.assertEqual(p["huburl"]["value"], "http://127.0.0.1:4340")

    def test_scale_and_position_say_they_apply_to_abc_only(self):
        """W는 화면 전체를 쓰고 크기·위치를 읽지 않는다(스펙 §10 W 배치)."""
        self.assertIn("A·B·C에서만", self.props["scale"]["text"])
        self.assertIn("A·B·C에서만", self.props["position"]["text"])
        self.assertIn("W", next(o["label"] for o in self.props["layout"]["options"] if o["value"] == "w"))

    def test_shell_loads_hub_files_without_iframe_or_navigation(self):
        """Wallpaper Engine 2.9.0.50부터 배경화면 페이지가 다른 주소로 이동하지 못하고, iframe 안의 /wall은 렌더러가
        사라진다. 껍데기가 허브의 화면 파일을 직접 불러온다."""
        html = (SHELL / "index.html").read_text(encoding="utf-8")
        shell = (SHELL / "shell.js").read_text(encoding="utf-8")
        self.assertNotIn("<iframe", html.lower())
        self.assertNotIn("iframe", shell.lower())
        self.assertNotIn("location.replace", shell)
        self.assertNotIn("location.href", shell)
        for el in ('id="stage"', 'id="app"', 'id="offline"'):
            self.assertIn(el, html)

if __name__ == "__main__":
    unittest.main()
