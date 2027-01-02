"""Synthetic independent settlement tests. No account, network or trading calls."""
from decimal import Decimal as D
from unittest import TestCase
from unittest.mock import patch
from . import z8_portfolio_review_inputs as p


class IndependentPath(TestCase):
    def setUp(self):
        self.cash = D("80000")
        self.positions = [(D(0),) * 4 for _ in range(7)]
        self.prev = dict(
            day="2026-12-30",
            proof="previous",
            approval=dict(core=[0, 0.1, 0, 0, 0, 0, 0], third=[0.0] * 4),
        )
        self.item = dict(
            day="2026-12-31",
            previous=self.prev["day"],
            opening_usdt="80000",
            marks={s: "2000" for s in p.h.ASSETS[:7]},
            pending={},
            funding_pnl_usdt="-2",
            decision_sha256="previous",
            fills=[
                dict(
                    symbol="ETHUSDT",
                    id=1,
                    side="BUY",
                    time=p.h.clock.times("2026-12-30")[2] + 60000,
                    qty="2",
                    price="1800",
                    commission="4",
                )
            ],
        )

    def calc(self):
        with patch.object(p.h, "stock", return_value={}):
            return p.settle(self.prev, self.cash, self.positions, self.item)

    def test_flat_and_net(self):
        net, _, held, _, ages, line = self.calc()
        self.assertEqual(net, D("80394"))
        self.assertEqual(line["gross_pnl_usdt"], "400")
        self.assertEqual(ages[1], 1.0)
        self.assertAlmostEqual(held[1], 4000 / 80394)
        self.assertEqual(self.positions[1][1], D("1800"))

    def test_no_cash_injection(self):
        self.item["deposit"] = 10000
        with self.assertRaises(ValueError):
            self.calc()

    def test_no_lookahead_or_duplicate(self):
        self.item["fills"].append(self.item["fills"][0])
        with self.assertRaises(ValueError):
            self.calc()
        self.item["fills"] = self.item["fills"][:1]
        self.item["fills"][0]["time"] = p.h.clock.times("2026-12-30")[2]
        with self.assertRaises(ValueError):
            self.calc()

    def test_cannot_substitute_snapshot_or_precomputed_weights(self):
        row = dict(
            day="2026-12-31", mark_days=["x"] * 253, signal={"direction": [0] * 64}, stock={}
        )
        with self.assertRaises(ValueError):
            p.empty_start(row["day"], self.cash, row)
        self.item["weights"] = {}
        with self.assertRaises(ValueError):
            self.calc()

    def test_mismatched_start(self):
        self.prev["proof"] = "other"
        with self.assertRaises(ValueError):
            self.calc()
        self.prev["proof"] = "previous"
        self.item["opening_usdt"] = "90000"
        with self.assertRaises(ValueError):
            self.calc()
