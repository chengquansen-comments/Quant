"""Small, offline checks for the V7 archive adapter."""
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from . import soxx_open_v7 as v7


class TestV7Archive(unittest.TestCase):
    days = ('2026-07-28', '2026-07-29')

    def setUp(self):
        a, b = self.days
        ledger = [dict(date=d, units=n / 2, nav=n, target=t, gross_close=.7,
                       overlay_fee=.002, borrow_cost=.001, cap_binding=False)
                  for d, n, t in [(a, 2., 1.), (b, 2.2, .75)]]
        signs = dict(SOXL=.2, SOXS=-.8, SPY=.4)
        self.source = dict(book=dict(ledger=ledger, status='ok', failure=None),
                           targets={a: .75, b: 1.25},
                           market={d: dict(date=d, close_signed_notional=signs.copy())
                                   for d in self.days})
        self.trades = dict(nav=[2., 2.2], gross=[.7, .7], turn=[0., .25])

    def load(self):
        a, b = self.days
        return v7._daily(self.source, self.trades, a, b, b)

    def test_signed_exposure_costs_and_clock(self):
        a, b = self.days
        rows = self.load()
        self.assertEqual(rows[a]['scope'], 'etf_proxy')
        self.assertEqual(rows[b]['scope'], 'native')
        self.assertAlmostEqual(rows[b]['ret'], .10)
        self.assertAlmostEqual(rows[b]['exposure'], 1.5)
        self.assertAlmostEqual(rows[b]['spy'], .2)
        self.assertEqual(rows[b]['turnover'], .25)
        self.assertEqual(rows[b]['overlay_fee'], .001)
        self.assertEqual(rows[b]['borrow_cost'], .0005)
        self.assertEqual(rows[a]['target'], rows[b]['opening_request'])
        self.assertEqual(rows[b]['target'], 1.25)
        self.source['targets'][b] = 2.
        self.assertEqual(rows[a], self.load()[a])

    def test_reject_misaligned_turnover_and_clock(self):
        self.trades['nav'][1] += .001
        with self.assertRaisesRegex(ValueError, 'NAV'):
            self.load()
        self.trades['nav'][1] = 2.2
        self.source['book']['ledger'][1]['target'] = 1.
        with self.assertRaisesRegex(ValueError, 'clock'):
            self.load()

    def test_reject_sign_flip_and_tampering(self):
        self.source['market'][self.days[0]]['close_signed_notional']['SOXS'] *= -1
        with self.assertRaisesRegex(ValueError, 'holdings'):
            self.load()
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'protocol.json'
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'evidence mismatch'):
                v7._read(path, sha256(b'original').hexdigest())
