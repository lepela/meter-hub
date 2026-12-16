import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from meter_hub.config import LaunchSettings, LaunchSpec, load_config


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
        self.assertEqual([s.name for s in c.sources], ["claude", "codex", "agy", "ghcp", "azsql"])
        self.assertEqual(c.limits, ["claude:5h", "claude:7d", "codex:primary", "codex:secondary",
                                    "agy:5h", "agy:7d", "ghcp:premium", "ghcp:month", "azsql:prod"])

    def test_default_source_addresses(self):
        s = {x.name: x for x in load_config(None).sources}
        self.assertEqual((s["claude"].url, s["claude"].sse_url),
                         ("http://127.0.0.1:4318/api/snapshot", "http://127.0.0.1:4318/stream"))
        self.assertEqual((s["codex"].url, s["codex"].sse_url),
                         ("http://127.0.0.1:8766/api/snapshot", "http://127.0.0.1:8766/api/events"))
        self.assertEqual((s["agy"].url, s["agy"].sse_url, s["agy"].poll_seconds, s["agy"].idle_after),
                         ("http://127.0.0.1:8768/api/snapshot", "http://127.0.0.1:8768/stream", 30, 600))
        self.assertEqual((s["ghcp"].url, s["ghcp"].sse_url, s["ghcp"].idle_after),
                         ("http://127.0.0.1:8767/api/snapshot", "http://127.0.0.1:8767/api/events", 600))
        self.assertEqual((s["azsql"].url, s["azsql"].poll_seconds, s["azsql"].idle_after),
                         ("http://127.0.0.1:4328/api/state", 300, 7200))

    def test_missing_file_gives_defaults(self):
        self.assertEqual(load_config(Path(self.tmp.name) / "nope.toml").port, 4340)

    def test_file_overrides_and_disables_source(self):
        c = load_config(self.write('[layout]\ndefault = "c"\nrotate_seconds = 20\n[sources.agy]\nenabled = false\n'))
        self.assertEqual((c.layout_default, c.rotate_seconds), ("c", 20))
        self.assertFalse(next(s for s in c.sources if s.name == "agy").enabled)

    def test_invalid_layout_falls_back_to_a(self):
        self.assertEqual(load_config(self.write('[layout]\ndefault = "z"\n')).layout_default, "a")

    def test_example_file_matches_defaults(self):
        """예시 파일은 실행 명령(launch)만 더한다. 나머지는 기본값과 같다."""
        example = load_config(Path(__file__).resolve().parents[1] / "config.example.toml")
        self.assertEqual(example.warnings, [])
        self.assertEqual(sorted(s.name for s in example.sources if s.launch), ["agy", "claude", "codex", "ghcp"])
        self.assertEqual(replace(example, sources=[replace(s, launch=None) for s in example.sources]),
                         load_config(None))


class LaunchConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, text):
        path = Path(self.tmp.name) / "config.toml"
        path.write_text(text, encoding="utf-8")
        return load_config(path)

    @staticmethod
    def source(cfg, name):
        return next(s for s in cfg.sources if s.name == name)

    def test_no_launch_table_means_none(self):
        cfg = load_config(None)
        self.assertTrue(all(s.launch is None for s in cfg.sources))
        self.assertEqual(cfg.launch, LaunchSettings())
        self.assertEqual(cfg.warnings, [])

    def test_reads_source_launch(self):
        cfg = self.load("[sources.codex.launch]\n"
                        "command = ['C:\\x\\python.exe', '-m', 'm', 'serve']\n"
                        "cwd = 'C:\\x'\n")
        self.assertEqual(self.source(cfg, "codex").launch,
                         LaunchSpec(["C:\\x\\python.exe", "-m", "m", "serve"], "C:\\x", True))
        self.assertIsNone(self.source(cfg, "claude").launch)

    def test_source_launch_can_be_disabled(self):
        cfg = self.load("[sources.codex.launch]\nenabled = false\ncommand = ['C:\\x\\p.exe']\ncwd = 'C:\\x'\n")
        self.assertFalse(self.source(cfg, "codex").launch.enabled)

    def test_reads_global_launch_settings(self):
        cfg = self.load("[launch]\nretry_seconds = 10\nmax_attempts = 1\nlog_dir = 'D:\\logs'\n")
        self.assertEqual(cfg.launch, LaunchSettings(retry_seconds=10, max_attempts=1, log_dir=Path("D:\\logs")))
        self.assertIsNone(self.load('[launch]\nlog_dir = ""\n').launch.log_dir)

    def test_azsql_launch_is_ignored_with_warning(self):
        cfg = self.load("[sources.azsql.launch]\ncommand = ['C:\\x\\pythonw.exe', 'run.pyw']\ncwd = 'C:\\x'\n")
        self.assertIsNone(self.source(cfg, "azsql").launch)
        self.assertEqual(len(cfg.warnings), 1)
        self.assertIn("azsql", cfg.warnings[0])

    def test_invalid_launch_is_ignored_with_warning(self):
        cases = ["command = []\ncwd = 'C:\\x'\n",
                 "command = 'C:\\x\\pythonw.exe x'\ncwd = 'C:\\x'\n",
                 "command = ['pythonw.exe', 'x']\ncwd = 'C:\\x'\n",
                 "command = ['C:\\x\\pythonw.exe', 1]\ncwd = 'C:\\x'\n",
                 "command = ['C:\\x\\pythonw.exe']\n"]
        for body in cases:
            with self.subTest(body=body):
                cfg = self.load("[sources.ghcp.launch]\n" + body)
                self.assertIsNone(self.source(cfg, "ghcp").launch)
                self.assertEqual(len(cfg.warnings), 1)
                self.assertIn("ghcp", cfg.warnings[0])

    def test_launch_that_is_not_a_table_is_ignored_with_warning(self):
        """M6 리뷰 #3: launch = false 같은 값이 AttributeError로 허브를 멈췄다."""
        for value in ("false", "[]", '"x"'):
            with self.subTest(value=value):
                cfg = self.load(f"[sources.codex]\nlaunch = {value}\n")
                self.assertIsNone(self.source(cfg, "codex").launch)
                self.assertEqual(len(cfg.warnings), 1)
                self.assertIn("codex", cfg.warnings[0])

    def test_source_enabled_must_be_boolean(self):
        """M6 리뷰 #4: enabled = "false"가 bool()로 True가 됐다. 쓸 수 없는 표로 보고 버린다."""
        cfg = self.load("[sources.codex.launch]\nenabled = \"false\"\ncommand = ['C:\\x\\p.exe']\ncwd = 'C:\\x'\n")
        self.assertIsNone(self.source(cfg, "codex").launch)
        self.assertEqual(len(cfg.warnings), 1)

    def test_global_settings_with_wrong_types_fall_back_safely(self):
        """전역 enabled가 불리언이 아니면 끈다. 숫자 칸이 숫자가 아니면 기본값을 쓴다. 각각 경고를 남긴다."""
        cfg = self.load('[launch]\nenabled = "false"\nretry_seconds = "abc"\nmax_attempts = true\nlog_dir = 3\n')
        self.assertFalse(cfg.launch.enabled)
        self.assertEqual((cfg.launch.retry_seconds, cfg.launch.max_attempts, cfg.launch.log_dir),
                         (LaunchSettings().retry_seconds, LaunchSettings().max_attempts, None))
        self.assertEqual(len(cfg.warnings), 4)

    def test_non_finite_numbers_fall_back_with_warning(self):
        """M7 리뷰 #1: inf·nan이 int() 변환에서 예외를 내 허브가 뜨지 못했다."""
        for value in ("inf", "nan", "-inf"):
            with self.subTest(value=value):
                cfg = self.load(f"[launch]\nretry_seconds = {value}\nmax_attempts = {value}\n")
                self.assertEqual((cfg.launch.retry_seconds, cfg.launch.max_attempts),
                                 (LaunchSettings().retry_seconds, LaunchSettings().max_attempts))
                self.assertEqual(len(cfg.warnings), 2)

    def test_huge_integers_fall_back_with_warning(self):
        """M7 재리뷰: float로 바꿀 수 없는 큰 정수가 math.isfinite에서 OverflowError를 냈다."""
        for value in ("-1" + "0" * 309, "1" + "0" * 309):
            with self.subTest(value=value[:4]):
                cfg = self.load(f"[launch]\nretry_seconds = {value}\n")
                self.assertEqual(cfg.launch.retry_seconds, LaunchSettings().retry_seconds)
                self.assertEqual(len(cfg.warnings), 1)

    def test_fractional_seconds_are_kept(self):
        """M7 리뷰 #2: 120.5초가 120으로 잘렸다. 초 칸은 소수를 그대로 쓰고, 횟수는 정수만 받는다."""
        cfg = self.load("[launch]\nstartup_grace_seconds = 120.5\nmax_attempts = 2.5\n")
        self.assertEqual(cfg.launch.startup_grace_seconds, 120.5)
        self.assertEqual(cfg.launch.max_attempts, LaunchSettings().max_attempts)
        self.assertEqual(len(cfg.warnings), 1)

    def test_launch_section_that_is_not_a_table_is_ignored(self):
        cfg = self.load("launch = 1\n")
        self.assertEqual(cfg.launch, LaunchSettings())
        self.assertEqual(len(cfg.warnings), 1)


if __name__ == "__main__":
    unittest.main()
