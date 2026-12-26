"""Synthetic tests for frozen attribution. No external inputs or historical trials."""
import unittest
from unittest.mock import patch

import numpy as np

from . import soxx_open_portfolio as book


class FrozenAttribution(unittest.TestCase):
    def setUp(self):
        self.days = ["2024-04-10", "2024-04-11", "2024-04-12"]
        src = dict(days=self.days, nav=np.array([100., 110., 99.]),
                   gross=np.array([.40, .90, .80]), held=np.array([.10, .40, .40]),
                   rates=np.array([[.03, .05, .021], [-.01, -.10, .012]]),
                   reserve=np.array([.30, .10]), step=np.array([.30, .20]),
                   core=np.array([.50, .50]), budget=np.array([.35, .45]),
                   old_fee=np.array([.001, .002]))
        ref = patch.object(book, "_source", return_value=src)
        ref.start()
        self.addCleanup(ref.stop)

    def test_replaces_only_semiconductor_and_resize(self):
        r = book.compare(self.days, [.10, -.20], [1., 2., 0.], "main")
        a, b, cash = r["baseline"], r["candidate"], r["cash"]
        np.testing.assert_allclose(a["nav"], [100000., 110000., 99000.])
        np.testing.assert_allclose(b["reserve"], a["reserve"])
        np.testing.assert_allclose(b["resize_fee"] / b["nav"][:-1], [.00015, .0002])
        np.testing.assert_allclose(b["legs"][:, 1] / b["nav"][:-1], [.035, -.09])
        np.testing.assert_allclose(b["legs"][:, 2] / b["nav"][:-1], [.02085, .0118])
        np.testing.assert_allclose(cash["nav"][1], 105100.)
        np.testing.assert_allclose(b["gross"][1] * b["nav"][1], 55000. + 77000.)
        np.testing.assert_allclose(b["gross"][2] * b["nav"][2], .36 * b["nav"][1])
        np.testing.assert_allclose(b["legs"].sum(axis=1), np.diff(b["nav"]))

    def test_next_close_cannot_move_fees_or_previous_equity(self):
        r = book.compare(self.days, [.10, -.20], [1., 2., 0.], "stress")["candidate"]
        cut = book.compare(self.days[:2], [.10], [1., 5.], "stress")["candidate"]
        np.testing.assert_array_equal(cut["nav"], r["nav"][:2])
        np.testing.assert_allclose(cut["resize_fee"][0], 45.)

    def test_interval_rebase_and_invalid_inputs(self):
        r = book.compare(self.days[1:], [0.], [0., 0.], "main")
        np.testing.assert_allclose(r["baseline"]["nav"], [100000., 90000.])
        for ds, net, gross in [(self.days[::2], [0.], [1., 1.]),
                               (self.days, [0., 0.], [0., -1., 0.]),
                               (self.days, [0., np.nan], [0., 0., 0.]),
                               (self.days, [0., 0., 0.], [0., 0., 0.])]:
            with self.assertRaises(ValueError):
                book.compare(ds, net, gross, "main")
