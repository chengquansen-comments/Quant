"""No network or actual account. Only synthetic admission and rejection cases."""
import unittest
from unittest.mock import patch
from . import z8_ms109b_takeover as t


class Takeover(unittest.TestCase):
    def setUp(self):
        self.args = [
            dict(
                request=[0, 0.17, 0.13, 0.11, -0.004, 0, 0], votes=[0.4, 0.6], brake=0.0
            ),
            3,
            [0, 0.20, 0.10, 0.18, -0.005, 0, 0, 0, 0, 0, 0],
            [0.0] * 11,
            [0, 13, 12, 13, 27, 0, 0],
            76000.0,
        ]

    def test_only_once(self):
        with patch.object(t, "RECEIPT") as path:
            path.exists.return_value = True
            with self.assertRaises(ValueError):
                t.run(1)

    def test_reject_unresolved(self):
        for col, idx, num in [(2, 9, 0.01), (2, 4, 0.1), (3, 0, 0.01), (4, 3, -1)]:
            prior = self.args[col][idx]
            self.args[col][idx] = num
            with self.assertRaises(ValueError):
                t.adopt(*self.args)
            self.args[col][idx] = prior

    def test_fresh(self):
        r = t.adopt(*self.args)
        self.assertEqual(r, t.adopt(*self.args))
        a = r["approval"]
        self.assertEqual(a["third"], [0.0, 0.0, 0.0, 0.025])
        self.assertEqual(a["state"]["age_cut"], [0.125, 0.125])
        self.assertEqual(r["frame"]["boost"], [1.0, 1.0])
        self.assertEqual(r["frame"]["prior_core"], self.args[2][:7])
        self.assertAlmostEqual(a["core"][1], 0.17 * 0.975 * 0.875)
        self.assertAlmostEqual(a["core"][2], 0.13 * 0.975 - 0.1 * 0.125)
        self.assertAlmostEqual(a["core"][4], -0.004 * 0.975 * 0.875)
        self.assertAlmostEqual(a["state"]["next_v7"][0], -0.004 * 0.975)
        self.assertTrue(a["review_pending"])
        self.assertFalse(a["submission_approved"])
        self.assertLessEqual(r["buy_first_pressure"], 0.80)

    def test_block_room(self):
        self.args[2][1] = 0.9
        with self.assertRaises(ValueError):
            t.adopt(*self.args)
