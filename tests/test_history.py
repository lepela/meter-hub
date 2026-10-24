import unittest

from meter_hub.history import MinuteBuffer
from meter_hub.model import Bins


class MinuteBufferTest(unittest.TestCase):
    def test_merge_overwrites_same_minute_and_series_pads_zero(self):
        b = MinuteBuffer(capacity=4)
        b.merge(Bins(60, 60, [1, 2]))
        b.merge(Bins(120, 60, [5, 6]))
        self.assertEqual(b.series(end_ts=180), Bins(0, 60, [0, 1, 5, 6]))

    def test_old_minutes_are_dropped(self):
        b = MinuteBuffer(capacity=2)
        b.merge(Bins(0, 60, [9, 9, 9]))
        self.assertEqual(b.series(end_ts=120), Bins(60, 60, [9, 9]))
        self.assertLessEqual(len(b._data), 2)

    def test_end_ts_inside_a_minute_is_floored(self):
        b = MinuteBuffer(capacity=2)
        b.merge(Bins(60, 60, [3, 4]))
        self.assertEqual(b.series(end_ts=150), Bins(60, 60, [3, 4]))


if __name__ == "__main__":
    unittest.main()
