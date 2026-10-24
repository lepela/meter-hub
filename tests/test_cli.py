import json
import unittest
from pathlib import Path

from meter_hub.cli import build_hub
from meter_hub.config import load_config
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
        next(s for s in cfg.sources if s.name == "kimi").enabled = False
        hub = build_hub(cfg, None)
        self.assertEqual(sorted(hub.runners), ["azsql", "claude", "codex"])
        self.assertTrue(all(isinstance(r, SourceRunner) for r in hub.runners.values()))


if __name__ == "__main__":
    unittest.main()
