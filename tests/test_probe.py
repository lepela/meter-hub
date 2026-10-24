import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from probe import KEEP, prune  # noqa: E402


class PruneTest(unittest.TestCase):
    def test_prune_keeps_whitelisted_nested_keys(self):
        data = {"now": 1, "sessions": [{"cwd": "C:\\Users\\x"}], "limits": {"5h": {"pct": 15}}}
        self.assertEqual(prune(data, {"now": True, "limits": True}), {"now": 1, "limits": {"5h": {"pct": 15}}})

    def test_prune_applies_keep_to_each_list_item(self):
        data = {"databases": [{"key": "prod", "resource_id": "/subscriptions/..", "remaining_pct": 77.0}]}
        self.assertEqual(prune(data, {"databases": {"key": True, "remaining_pct": True}}),
                         {"databases": [{"key": "prod", "remaining_pct": 77.0}]})

    def test_keep_has_all_four_sources(self):
        self.assertEqual(set(KEEP), {"claude", "codex", "kimi", "azsql"})


if __name__ == "__main__":
    unittest.main()
