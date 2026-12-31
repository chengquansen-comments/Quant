"""No real-account inputs or network in these checks."""
import unittest
from copy import deepcopy
import numpy as np
from . import z8_ms109b_continuation as c


class TestContinuation(unittest.TestCase):
    def setUp(self):
        self.r = dict(
            day="2026-12-30",
            prior="2026-12-29",
            slot=3,
            votes=[0.4, 0.6],
            brake=0.0,
            request=[0, 0.16, 0.13, 0.12, -0.005, 0, 0],
        )
        self.h = np.array([0, 0.15, 0.12, 0.1, -0.004, 0, 0, 0, 0, 0, 0])
        self.age = [0, 14, 12, 13, 28, 0, 0]
        self.prev = c.first.adopt(self.r, 3, self.h, np.zeros(11), self.age, 75000.0)

    def calc(self, held=None, pend=None):
        return c.advance(
            self.prev,
            self.r,
            self.h if held is None else held,
            np.zeros(11) if pend is None else pend,
            self.age,
            75000.0,
        )

    def test_continuity(self):
        z = self.calc()
        self.assertEqual(
            z["frame"]["prior_core"][4:], self.prev["continuation"]["next_v7"]
        )
        self.assertAlmostEqual(z["continuation"]["ramp"], 0.075)
        self.assertAlmostEqual(z["approval"]["state"]["age_cut"][1], 0.25)
        self.assertFalse(z["approval"]["submission_approved"])
        self.assertTrue(z["approval"]["review_pending"])
        self.assertEqual(z["continuation"]["window"][0], self.r["request"])

    def test_no_stale_or_gap(self):
        for d in ("2026-12-29", "2026-12-31"):
            self.r["day"] = d
            with self.assertRaises(ValueError):
                self.calc()

    def test_holdings_do_not_change_signal(self):
        orig = deepcopy(self.r)
        for amount in (0.0, 0.00001, 0.05, 0.15):
            h = self.h.copy()
            h[1] = amount
            self.age[1] = 10 if amount else 0
            self.calc(h)
            self.assertEqual(self.r, orig)
        self.r["request"][1] = 0.0
        self.assertEqual(self.calc()["approval"]["core"][1], 0.0)

    def test_old_inventory(self):
        for j in (7, 10):
            z = self.h.copy()
            z[j] = 0.01
            with self.assertRaises(ValueError):
                self.calc(z)

    def test_amounts(self):
        q = dict(symbol="SOLUSDT", orderId=1, executedQty="1", cumQuote="30")
        a = dict(
            orders=[q],
            fills=[dict(symbol="SOLUSDT", orderId=1, qty="1", quoteQty="30")],
        )
        c.check_fills(a)
        q["cumQuote"] = "31"
        with self.assertRaises(ValueError):
            c.check_fills(a)
