import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from probe import ERROR_PLACEHOLDER, KEEP, prune, sanitize  # noqa: E402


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


class SanitizeTest(unittest.TestCase):
    def test_error_strings_are_replaced_at_any_depth(self):
        data = {"error": "ResourceNotFound /subscriptions/x/rg",
                "databases": [{"key": "prod", "error": "az: C:\\Users\\x failed"}, {"key": "dev", "error": None}]}
        self.assertEqual(sanitize(data), {"error": ERROR_PLACEHOLDER,
                                          "databases": [{"key": "prod", "error": ERROR_PLACEHOLDER},
                                                        {"key": "dev", "error": None}]})

    def test_placeholder_carries_no_original_text(self):
        self.assertNotIn("subscriptions", ERROR_PLACEHOLDER)
        self.assertTrue(ERROR_PLACEHOLDER)

    def test_other_keys_untouched(self):
        data = {"label": "운영", "remaining_pct": 82.8, "series": [[1, 0.5]]}
        self.assertEqual(sanitize(data), data)


if __name__ == "__main__":
    unittest.main()
