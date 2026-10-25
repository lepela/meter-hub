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
        self.assertEqual([o["value"] for o in p["layout"]["options"]], ["a", "b", "c"])
        self.assertEqual(p["layout"]["value"], "a")
        self.assertEqual(p["huburl"]["value"], "http://127.0.0.1:4340")

    def test_shell_does_not_use_iframe(self):
        self.assertNotIn("<iframe", (SHELL / "index.html").read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
