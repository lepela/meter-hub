import time
import unittest

from meter_hub.model import Limit, local_midnight, safe_int, to_epoch


class ModelTest(unittest.TestCase):
    def test_to_epoch_accepts_seconds_millis_and_iso(self):
        self.assertEqual(to_epoch(1761200000), 1761200000.0)
        self.assertEqual(to_epoch(1761200000123), 1761200000.123)
        self.assertEqual(to_epoch("2026-10-23T09:30:00Z"), 1792747800.0)
        self.assertIsNone(to_epoch(None))
        self.assertIsNone(to_epoch("bad"))

    def test_safe_int_treats_none_negative_and_junk_as_zero(self):
        self.assertEqual([safe_int(v) for v in (None, -5, "x", 7, 7.9)], [0, 0, 0, 7, 7])

    def test_local_midnight_is_start_of_local_day(self):
        now = time.mktime((2026, 10, 23, 15, 0, 0, 0, 0, -1))
        self.assertEqual(local_midnight(now), time.mktime((2026, 10, 23, 0, 0, 0, 0, 0, -1)))

    def test_local_midnight_near_epoch_does_not_raise(self):
        self.assertLessEqual(local_midnight(0), 0)

    def test_limit_reset_passed(self):
        self.assertTrue(Limit("claude:5h", "Claude 5시간", 40.0, 100.0, 90.0).reset_passed(101.0))
        self.assertFalse(Limit("claude:5h", "Claude 5시간", 40.0, None, 90.0).reset_passed(101.0))


if __name__ == "__main__":
    unittest.main()
