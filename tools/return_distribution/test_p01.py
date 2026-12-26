"""Tests need no accounts or market data. Run from the project root."""
import unittest

from .build import derived, development_labels
from .summarize import payoff, support


class TargetTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(asset="A", ready=1, day=f"2023-12-{i+1:02d}", cutoff_at=100 + i) for i in range(5)
        ]
        self.bars = [
            dict(close=c, observed_at=t) for c, t in zip([100, 80, 100, 110, 90], [20, 80, 30, 40, 50])
        ]

    def labels(self):
        return list(development_labels(self.rows, self.bars, 2))

    def test_tie_with_adverse_path(self):
        first = self.labels()[0]
        self.assertEqual(first["side"], 0)
        self.assertEqual(first["max_up"], 0)
        self.assertAlmostEqual(first["max_down"], 0.20)
        self.assertEqual(first["maturity_at"], 102)
        self.assertEqual(first["observed_maturity_at"], 80)
        self.assertEqual([v["nonoverlap"] for v in self.labels()], [1, 0, 1])

    def test_missing_and_truncation(self):
        self.bars[1] = {}
        self.assertEqual([v["day"] for v in self.labels()], ["2023-12-03"])
        self.rows[4]["day"] = "2024-01-01"
        self.assertEqual(self.labels(), [])

    def test_payoff_without_one_side(self):
        self.assertIsNone(payoff([0, 0.05])[-1])
        self.assertIsNone(payoff([-0.02])[-1])
        self.assertEqual(payoff([-0.02, 0, 0.04]), (0.04, 0.02, 2))

    def test_prior_volume_only(self):
        bars = [dict(activity=i + 1, open=2, high=4, low=1, close=2) for i in range(21)]
        bars[-1]["activity"] = 105
        self.assertEqual(derived(bars, 20, [0] * 21, 252)["vol_ratio20"], 10)
        bars[3] = {}
        self.assertIsNone(derived(bars, 20, [0] * 21, 252)["vol_ratio20"])

    def test_repeated_pressure_days(self):
        series = [
            dict(day=f"2021-01-{i+1:02d}", ready=1, vol_ratio20=v, body=-0.01, r20=0.01)
            for i, v in enumerate([2, 2, 1, 2, 1, 2, 2])
        ]
        signal = list(support("A", series, 1.5))[-1]
        self.assertEqual((signal["days"], signal["episodes"], signal["spaced_5"]), (5, 3, 2))


if __name__ == "__main__":
    unittest.main()
