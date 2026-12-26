import math
import unittest
from types import SimpleNamespace
import numpy as np

from .engine import crps, benchmark, partitions, distribution, outcomes, scores, GATES
from .model import fit, choose, forecast_summary
from .research import verdict, holdout


class TestPlan(unittest.TestCase):
    def test_crps(self):
        v = np.array([-0.05, 0, 0.1, 0.1, 0.3])
        for r in [-0.4, 0.08, 0.8]:
            self.assertAlmostEqual(crps(v, r), np.abs(v - r).mean() - 0.5 * np.abs(v[:, None] - v).mean())

    def test_purge(self):
        for h in [1, 5, 10, 20]:
            s = partitions(1157, h)
            for a, b in (
                ("fit", "residual"),
                ("residual", "select"),
                ("select", "calibrate"),
                ("refit", "calibrate"),
            ):
                self.assertLess(s[a][-1] + 2 * h, s[b][0])
            self.assertLess(s["calibrate"][-1] + 2 * h, 1157)
            self.assertTrue((np.diff(s["select"]) == h).all())

    def test_flat_paths(self):
        y = np.log1p([[0.2, 0.15], [-0.12, 0.01], [0.08, -0.1], [-0.04, 0.0]])
        f, s = forecast_summary(y, 0.05)
        self.assertEqual(f["p_flat"], 0.25)
        self.assertEqual(f["1.0"]["p_finish_up_after_hit_down"], 0.25)
        self.assertEqual(f["1.0"]["p_finish_down_after_hit_up"], 0.25)
        self.assertAlmostEqual(
            f["mean_return"], f["p_up"] * f["gain_if_up"] - f["p_down"] * f["loss_if_down"]
        )
        self.assertTrue((scores(*s, outcomes(np.expm1(y[1]))) >= 0).all())

    def test_no_future_and_refit(self):
        r = np.random.default_rng(0)
        p = SimpleNamespace(
            x={"rv20": r.uniform(0.1, 0.8, 600), "r20": r.normal(size=600)}, days=list(range(600))
        )
        y = r.normal(size=(600, 5))
        y[401, -1] = 0
        idx, cal = np.arange(360), np.arange(401, 491, 5)
        q, meta = fit(p, y, idx, cal, "C3")
        actual = q(508)
        self.assertTrue(np.array_equal(actual[0], y[401]))
        before = [benchmark(p, y, 508, 5, k).copy() for k in ["B0", "B1", "B2"]]
        p.x["r20"][509:] += 30
        y[498:] -= 10
        new, _ = fit(p, y, idx, cal, "C3")
        np.testing.assert_allclose(actual, new(508))
        for i, k in enumerate(["B0", "B1", "B2"]):
            np.testing.assert_allclose(before[i], benchmark(p, y, 508, 5, k))
        self.assertEqual(len(before[1]), 252)

    def test_worst_side(self):
        cell = dict(winners=["B0"] * 6, models={"B0": dict(scores=[1] * 6)})
        trials = {
            "C4": dict(status="ok", columns=["x"], scores=[0.1, 0.1, 0.1, 1.2, 0.1, 0.1]),
            "C5": dict(status="ok", columns=["x", "y"], scores=[0.9] * 6),
        }
        self.assertEqual(choose(cell, trials)["key"], "C5")

    def test_gates_and_seal(self):
        v = [
            dict(phase=0, truth=[(-1) ** i], control=[1] * 6, loss=[1, 1, 0.8, 1.2, 0.8, 1.2])
            for i in range(24)
        ]
        r = verdict([dict(rows=v), dict(rows=v)])
        self.assertEqual(
            [r[k]["status"] for k in GATES],
            ["insufficient", "insufficient", "pass", "fail", "pass", "fail"],
        )
        with self.assertRaises(ValueError):
            holdout(None, None, {})


if __name__ == "__main__":
    unittest.main()
