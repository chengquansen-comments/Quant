import math
import unittest
from datetime import date, datetime, timezone

from research_hub.m2b import next_ny_midnight, series_trace


def millis(raw):
    return int(datetime.fromisoformat(raw).replace(tzinfo=timezone.utc).timestamp() * 1000)


def row(day, vintage, revision, value, received="2024-04-08T12:00:00", commit="2024-04-08T12:30:00"):
    return {"observation_time": millis(day), "vintage_start": vintage, "revision": revision,
            "value": value, "collected_at": millis(received), "system_committed_at": millis(commit),
            "operational_visible_at": millis(commit)}


class TestVintageAvailability(unittest.TestCase):
    def test_public_record_and_batch_receipt_use_separate_clocks(self):
        rows = [row("2024-01-03", "2024-01-04", "first", 100),
                row("2024-04-03", "2024-04-04", "second", 200),
                row("2024-01-03", "2024-04-10", "revision", 125,
                    "2024-04-12T12:00:00", "2024-04-12T12:30:00")]
        days = [date.fromisoformat(text) for text in ("2024-04-04","2024-04-05","2024-04-08","2024-04-11","2024-04-18")]
        public = series_trace(rows, days, False)
        strict = series_trace(rows, days, True)
        self.assertIsNone(public[0]["x"])
        self.assertAlmostEqual(public[1]["x"], math.log(2))
        self.assertIsNone(strict[1]["x"])
        self.assertAlmostEqual(strict[2]["x"], math.log(2))
        self.assertAlmostEqual(public[3]["x"], math.log(200 / 125))
        self.assertAlmostEqual(strict[3]["x"], math.log(2))
        self.assertEqual(public[4]["missing"], "older_than_14_days")

    def test_next_new_york_midnight_accounts_for_dst(self):
        self.assertEqual(next_ny_midnight("2024-01-04").hour, 5)
        self.assertEqual(next_ny_midnight("2024-04-04").hour, 4)
