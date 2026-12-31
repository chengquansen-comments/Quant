"""Read-only synthetic tests for the MS185EM adoption branch."""
from . import z8_ms185em_handoff as h
import unittest
import numpy as np


class Adoption(unittest.TestCase):
    def setUp(self):
        self.row = dict(
            day=h.DAY,
            prior="2026-12-29",
            semi_base=1.0,
            semi_used=1.0,
            prior_base=1.0,
            request=[0, 0.17, 0.13, 0.12, -0.004, 0, 0],
            brake=0.0,
            selection=dict(
                day=h.DAY, lead=0, valid=[True, False, False, True], guard=[0] * 4
            ),
            votes=[0.4, 0.65],
        )
        self.days = list(h.clock.model.x.PH.F.schedule("2025-12-01", "2027-01-04"))
        self.series = np.exp(np.cumsum(np.random.default_rng(185).normal(
            0.0, 0.02, size=(len(self.days), 2)), axis=0))
        self.assign()
        self.qty = [0, 0.15, 0.12, 0.1, -0.005, 0, 0, 0, 0, 0, 0]
        self.age = [0, 14, 12, 13, 28, 0, 0]
        self.pending = [0.0] * 11

    def assign(self):
        j = self.days.index(self.row["day"])+1
        series = self.series[j-253:j].tolist()
        votes, energy = h.rv.kernel.signals(series)
        self.row.update(mark_days=self.days[j-253:j], sleeve_marks=series, energy=energy.tolist(),
                        votes=votes[::2].tolist())

    def test_rejects_bad_marks(self):
        self.row["sleeve_marks"].pop()
        with self.assertRaises(ValueError):
            self.run_case()

    def test_prefix_changed(self):
        prev = dict(self.run_case(), strategy=h.ID, day=h.DAY)
        self.row.update(day="2026-12-31", prior=h.DAY)
        self.row["selection"]["day"] = self.row["day"]
        self.assign()
        self.series[-50,0] *= 1.01
        self.assign()
        with self.assertRaisesRegex(ValueError, "252"):
            self.run_case(prev)

    def test_third_occupied(self):
        self.qty[7] = .001
        with self.assertRaises(ValueError):
            self.run_case()

    def test_reject_incorrect_gear(self):
        self.row.update(semi_base=1.4, semi_used=1.4)
        with self.assertRaises(ValueError):
            self.run_case()

    def run_case(self, prev=None):
        return h.allocate(self.row, prev, self.qty, self.pending, self.age, 76000.0)

    def test_start(self):
        z = self.run_case()
        self.assertTrue(z["paused"])
        self.assertEqual(z["approval"]["third"], [0.0] * 4)
        self.assertEqual(z["approval"]["state"]["age_cut"], [0.125, 0.125])
        self.assertEqual(z["approval"]["enhancement"]["boost"], [1.0, 1.0])
        self.assertAlmostEqual(z["frame"]["reserve"], 0.025)
        self.assertEqual(z["initial_at_adoption"]["intention"], [0.0] * 7)
        self.assertEqual(z["frame"]["prior_core"], self.qty[:7])
        self.assertFalse(z["approval"]["submission_approved"])
        self.assertEqual(z, self.run_case())

    def test_no_fill_lends_rights(self):
        a = self.run_case()
        self.qty[1] = 0.0
        self.age[1] = 0.0
        b = self.run_case()
        self.assertEqual(
            a["approval"]["crypto_buy_class"], b["approval"]["crypto_buy_class"]
        )
        self.assertEqual(
            a["approval"]["state"]["intention"], b["approval"]["state"]["intention"]
        )

    def test_stop(self):
        self.pending[1] = 0.01
        with self.assertRaises(ValueError):
            self.run_case()
        self.pending[1] = 0.0
        self.row["day"] = "2026-12-31"
        with self.assertRaises(ValueError):
            self.run_case()

    def test_adjacent(self):
        prev = dict(self.run_case(), strategy=h.ID, day=h.DAY)
        self.row.update(day="2026-12-31", prior=h.DAY, semi_base=1.4, semi_used=1.2)
        self.row["selection"]["day"] = self.row["day"]
        self.assign()
        with self.assertRaises(ValueError):
            self.run_case(dict(prev, strategy="other"))
        a = self.run_case(prev)
        self.assertEqual(
            a["frame"]["prior_core"][4:], prev["approval"]["state"]["next_v7"]
        )
        self.assertEqual(a["approval"]["state"]["semi_base"], 1.4)
        self.assertEqual(a["approval"]["state"]["age_cut"][1], 0.25)
        self.assertTrue(a["paused"])
        nextrow = dict(a, strategy=h.ID, day=self.row["day"])
        self.row.update(
            day="2027-01-04",
            prior="2026-12-31",
            semi_base=1.4,
            prior_base=1.4,
            semi_used=1.4,
        )
        self.row["selection"]["day"] = self.row["day"]
        self.assign()
        b = self.run_case(nextrow)
        self.assertFalse(b["paused"])
        self.assertAlmostEqual(b["approval"]["third"][0], 0.025)
