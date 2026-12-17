import unittest

from meter_hub import session_alerts as sa


def item(sid, state, ts=1.0, seen=False):
    return {"session_id": sid, "state": state, "state_ts": ts, "seen": seen}


class BadgeTest(unittest.TestCase):
    def test_counts_only_unseen_attention_states(self):
        live = {"unseen": {"waiting": 1, "decision": 2, "error": 0, "done": 4}}
        self.assertEqual(sa.badge(live), "3")
        self.assertEqual(sa.badge({"unseen": {"waiting": 12}}), "9+")
        self.assertEqual(sa.badge({"unseen": {"done": 3}}), "")
        self.assertEqual(sa.badge(None), "")

    def test_tooltip_lists_nonzero_states_in_order(self):
        live = {"counts": {"working": 2, "waiting": 1, "decision": 0, "done": 3, "error": 1}}
        self.assertEqual(sa.tooltip(live), "Meter Hub · 대기 1 · 오류 1 · 완료 3 · 작업 중 2")
        self.assertEqual(sa.tooltip({}), "Meter Hub")


class WakeTest(unittest.TestCase):
    def test_first_snapshot_only_remembers(self):
        w = sa.WakeTracker()
        self.assertFalse(w.update([item("a", "waiting")]))

    def test_new_unseen_waiting_or_decision_wakes(self):
        w = sa.WakeTracker()
        w.update([item("a", "working")])
        self.assertTrue(w.update([item("a", "decision", ts=2.0)]))
        self.assertFalse(w.update([item("a", "decision", ts=2.0)]))           # 같은 상태는 한 번만
        self.assertFalse(w.update([item("b", "waiting", seen=True)]))          # 확인한 것은 띄우지 않는다
        self.assertFalse(w.update([item("c", "done")]))                        # 완료·작업 중은 띄우지 않는다


if __name__ == "__main__":
    unittest.main()
