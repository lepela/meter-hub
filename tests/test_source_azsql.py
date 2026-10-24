import json
import unittest
from pathlib import Path

from meter_hub.model import to_epoch
from meter_hub.sources import azsql

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "azsql.json").read_text(encoding="utf-8"))


class AzsqlParseTest(unittest.TestCase):
    def test_remaining_becomes_used_percent(self):
        p = {"polled_at": "2026-10-23T05:05:00+00:00",
             "databases": [{"key": "prod", "label": "운영", "remaining_pct": 77.0,
                            "reset_at": "2026-11-01T00:00:00+00:00", "ok": True}]}
        r = azsql.parse(p, now=0)
        self.assertEqual([(l.key, l.label, l.used_pct) for l in r.limits], [("azsql:prod", "Azure SQL 운영", 23.0)])
        self.assertEqual(r.observed_at, to_epoch("2026-10-23T05:05:00+00:00"))

    def test_database_without_remaining_has_none_percent(self):
        r = azsql.parse({"databases": [{"key": "dev", "label": "개발", "ok": False, "remaining_pct": None}]}, now=0)
        self.assertIsNone(r.limits[0].used_pct)

    def test_limit_observed_at_is_as_of_not_polled_at(self):
        p = {"polled_at": "2026-10-24T13:21:33+00:00",
             "databases": [{"key": "prod", "label": "운영", "remaining_pct": 82.8, "as_of": "2026-10-23T18:00:00Z"}]}
        self.assertEqual(azsql.parse(p, now=0).limits[0].observed_at, to_epoch("2026-10-23T18:00:00Z"))

    def test_fixture_has_prod_and_dev(self):
        r = azsql.parse(FIXTURE, now=0)
        self.assertEqual([l.key for l in r.limits], ["azsql:prod", "azsql:dev"])
        self.assertEqual((r.today, r.minute_tokens), (None, None))


if __name__ == "__main__":
    unittest.main()
