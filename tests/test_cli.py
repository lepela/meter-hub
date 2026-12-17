import json
import unittest
from pathlib import Path

from meter_hub.cli import build_hub, build_supervisor
from meter_hub.config import LaunchSettings, load_config
from meter_hub.launcher import Supervisor
from meter_hub.runner import FixtureRunner, SourceRunner

FIXTURES = Path(__file__).parent / "fixtures"
CAPTURED = json.loads((FIXTURES / "_meta.json").read_text(encoding="utf-8"))["captured_at"]


class BuildHubTest(unittest.TestCase):
    def test_fixture_mode_freezes_clock_and_fills_buffers(self):
        hub = build_hub(load_config(None), FIXTURES)
        self.assertTrue(all(isinstance(r, FixtureRunner) for r in hub.runners.values()))
        state = hub.state()
        self.assertEqual(state["now"], CAPTURED)
        claude = json.loads((FIXTURES / "claude.json").read_text(encoding="utf-8"))
        expected_last = claude["burn"]["series"]["input"][-1] + claude["burn"]["series"]["output"][-1]
        self.assertEqual(state["minutes"]["series"]["claude"][-1], expected_last)

    def test_live_mode_builds_runners_for_enabled_sources_only(self):
        cfg = load_config(None)
        next(s for s in cfg.sources if s.name == "agy").enabled = False
        hub = build_hub(cfg, None)
        self.assertEqual(sorted(hub.runners), ["azsql", "claude", "codex", "ghcp"])
        self.assertTrue(all(isinstance(r, SourceRunner) for r in hub.runners.values()))


class BuildSupervisorTest(unittest.TestCase):
    def test_live_mode_builds_supervisor_unless_no_launch(self):
        cfg = load_config(None)
        hub = build_hub(cfg, None)
        self.assertIsInstance(build_supervisor(cfg, hub, no_launch=False, fixtures=None), Supervisor)
        self.assertIsNone(build_supervisor(cfg, hub, no_launch=True, fixtures=None))

    def test_fixture_mode_and_disabled_launch_build_nothing(self):
        cfg = load_config(None)
        self.assertIsNone(build_supervisor(cfg, build_hub(cfg, FIXTURES), no_launch=False, fixtures=FIXTURES))
        cfg.launch = LaunchSettings(enabled=False)
        self.assertIsNone(build_supervisor(cfg, build_hub(cfg, None), no_launch=False, fixtures=None))

    def test_serve_accepts_no_launch_flag(self):
        from unittest import mock

        from meter_hub import cli
        with mock.patch.object(cli, "_serve", return_value=0) as serve:
            self.assertEqual(cli.main(["serve", "--no-launch"]), 0)
        self.assertTrue(serve.call_args.args[0].no_launch)


class CommandsTest(unittest.TestCase):
    def test_autostart_status(self):
        from unittest import mock

        from meter_hub import autostart, cli
        with mock.patch.object(autostart, "is_enabled", return_value=False):
            self.assertEqual(cli.main(["autostart", "status"]), 0)

    def test_autostart_on_uses_repo_run_pyw(self):
        from unittest import mock

        from meter_hub import autostart, cli
        with mock.patch.object(autostart, "enable") as enable:
            self.assertEqual(cli.main(["autostart", "on"]), 0)
        pythonw, script, name = enable.call_args.args
        self.assertEqual((pythonw.name.lower(), script.name, name), ("pythonw.exe", "run.pyw", "meter-hub"))
        self.assertTrue(script.is_file())

    def test_autostart_widget_uses_repo_widget_pyw(self):
        from unittest import mock

        from meter_hub import autostart, cli
        with mock.patch.object(autostart, "enable") as enable:
            self.assertEqual(cli.main(["autostart", "on", "--widget"]), 0)
        _, script, name = enable.call_args.args
        self.assertEqual((script.name, name), ("widget.pyw", "meter-hub-widget"))
        self.assertTrue(script.is_file())

    def test_install_wallpaper_missing_dir_returns_error(self):
        from meter_hub import cli
        self.assertEqual(cli.main(["install-wallpaper", "--we-dir", str(FIXTURES / "nope")]), 1)


if __name__ == "__main__":
    unittest.main()
