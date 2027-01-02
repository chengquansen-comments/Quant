import unittest
from copy import deepcopy
from datetime import datetime
from . import fees, daily


class Tests(unittest.TestCase):
    def setUp(self):
        self.fills = [
            dict(symbol="ETHUSDT", id=1, time=600000, commission="0.01", commissionAsset="BNB"),
            dict(symbol="SOLUSDT", id=2, time=601001, commission="0.2", commissionAsset="USDT"),
        ]
        self.bar = [540000, "600", "601", "599", "600", "1", 599999]

    def test_observed_prior_close_not_current(self):
        old = deepcopy(self.fills)
        xs, proof = fees.normalize(self.fills, lambda t: self.bar)
        self.assertEqual(self.fills, old)
        self.assertEqual([f["commission"] for f in xs], ["6.00", "0.2"])
        self.assertEqual(xs, fees.recheck(old, proof))
        proof["items"][0]["rate"] = "601"
        with self.assertRaises(ValueError):
            fees.recheck(old, proof)

    def test_bad_fee_source(self):
        for bar in (
            [600000, "600", "601", "599", "600", "1", 659999],
            self.bar[:5] + ["0", 599999],
            self.bar[:-1] + [600000],
        ):
            with self.assertRaises(ValueError):
                fees.normalize(self.fills, lambda t: bar)
        self.fills[0]["commissionAsset"] = "UNTYPED"
        with self.assertRaises(ValueError):
            fees.normalize(self.fills, lambda t: self.bar)

    def test_duplicates_are_blocked(self):
        with self.assertRaises(ValueError):
            fees.normalize(self.fills + self.fills[:1], lambda t: self.bar)

    def test_only_actual_scheduled_time(self):
        for hour, minute, expected in ((5, 19, False), (5, 20, True), (5, 21, False), (8, 0, False)):
            t = datetime(2027, 1, 3, hour, minute, tzinfo=daily.ZONE)
            self.assertEqual(daily.eligible(t), expected)
