import tempfile
import unittest
from pathlib import Path

from meter_hub.config import load_config


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        path = Path(self.tmp.name) / "config.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_defaults_when_no_file(self):
        c = load_config(None)
        self.assertEqual((c.port, c.layout_default, c.rotate_seconds), (4340, "a", 0))
        self.assertEqual([s.name for s in c.sources], ["claude", "codex", "kimi", "ghcp", "azsql"])
        self.assertEqual(c.limits, ["claude:5h", "claude:7d", "codex:primary", "codex:secondary",
                                    "kimi:limit5h", "kimi:monthTotal", "ghcp:premium", "ghcp:month", "azsql:prod"])

    def test_default_source_addresses(self):
        s = {x.name: x for x in load_config(None).sources}
        self.assertEqual((s["claude"].url, s["claude"].sse_url),
                         ("http://127.0.0.1:4318/api/snapshot", "http://127.0.0.1:4318/stream"))
        self.assertEqual((s["codex"].url, s["codex"].sse_url),
                         ("http://127.0.0.1:8766/api/snapshot", "http://127.0.0.1:8766/api/events"))
        self.assertEqual((s["kimi"].url, s["kimi"].sse_url, s["kimi"].poll_seconds),
                         ("http://127.0.0.1:8765/api/data", None, 60))
        self.assertEqual((s["ghcp"].url, s["ghcp"].sse_url, s["ghcp"].idle_after),
                         ("http://127.0.0.1:8767/api/snapshot", "http://127.0.0.1:8767/api/events", 600))
        self.assertEqual((s["azsql"].url, s["azsql"].poll_seconds, s["azsql"].idle_after),
                         ("http://127.0.0.1:4328/api/state", 300, 7200))

    def test_missing_file_gives_defaults(self):
        self.assertEqual(load_config(Path(self.tmp.name) / "nope.toml").port, 4340)

    def test_file_overrides_and_disables_source(self):
        c = load_config(self.write('[layout]\ndefault = "c"\nrotate_seconds = 20\n[sources.kimi]\nenabled = false\n'))
        self.assertEqual((c.layout_default, c.rotate_seconds), ("c", 20))
        self.assertFalse(next(s for s in c.sources if s.name == "kimi").enabled)

    def test_invalid_layout_falls_back_to_a(self):
        self.assertEqual(load_config(self.write('[layout]\ndefault = "z"\n')).layout_default, "a")

    def test_example_file_matches_defaults(self):
        example = Path(__file__).resolve().parents[1] / "config.example.toml"
        self.assertEqual(load_config(example), load_config(None))


if __name__ == "__main__":
    unittest.main()
