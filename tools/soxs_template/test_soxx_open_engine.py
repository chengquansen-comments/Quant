"""Synthetic sessions only. No archives or strategy performance data."""
from datetime import date, timedelta
from types import SimpleNamespace
import unittest

import numpy as np

from .soxx_open_engine import Rule, execute, plans, replay
from .soxx_open_support import rank, support, week_ends


def panel(weeks=1, symbols=('SOXX', 'B', 'A')):
    # Thursday, Friday, Monday per week. Prices reset between synthetic weeks.
    start = date(2024, 1, 4)
    days = tuple((start + timedelta(days=7 * i + offset)).isoformat()
                 for i in range(weeks) for offset in (0, 1, 4))
    closes = np.full((len(days), len(symbols)), 100.)
    closes[1::3, 0] = 101.
    closes[1::3, 1:] = 110.
    members = np.ones(closes.shape, bool)
    members[:, 0] = False
    return SimpleNamespace(days=days, symbols=symbols, opens=closes.copy(),
                           closes=closes, members=members)


class TestSelection(unittest.TestCase):
    def test_calendar_and_rank_require_positive_relative_and_absolute_return(self):
        self.assertEqual(week_ends(['2020-12-31', '2021-01-01', '2021-01-04']), [1])
        p = panel(symbols=('SOXX', 'B', 'A', 'C', 'D', 'E', 'F'))
        p.closes[1] = [102., 110., 110., 102., 99., 120., 130.]
        p.members[1, 5] = False
        p.closes[0, 6] = np.nan
        gain, winners = rank(p, 1, 1)
        self.assertAlmostEqual(gain, np.log(1.02))
        self.assertEqual(winners, [2, 1])
        p.closes[1, 0] = 90.
        self.assertEqual(rank(p, 1, 1)[1], [2, 1, 3])
        with self.assertRaises(ValueError):
            rank(p, 1, 2)
        p.closes[1, 0] = np.nan
        with self.assertRaises(ValueError):
            rank(p, 1, 1)

    def test_breadth_counts_runs_separately_from_weeks(self):
        p = panel(34, ('SOXX', 'A', 'B', 'C', 'D'))
        p.closes[:, 0] = np.arange(len(p.days)) + 100.
        p.closes[:, 1:] = (100. * 1.02 ** np.arange(len(p.days)))[:, None]
        p.members[91:97, 1] = False
        totals = support(p, p.days[85], p.days[-1])
        for h in (42, 63, 84):
            self.assertEqual(totals[f'{h}_qualified_4']['all'],
                             dict(on=4, off=2, on_runs=2, off_runs=1))
            self.assertEqual(totals[f'{h}_qualified_6']['all']['off_runs'], 1)
            self.assertEqual(totals[f'{h}_sector']['all']['on'], 6)

    def test_staged_risk_never_rotates_to_new_leader_on_a_cut(self):
        p = panel(8)
        p.closes[10:17:3, 0] = 95.
        p.closes[10:17:3, 1] = 150.
        events = list(plans(p, 1, len(p.days)-1, Rule(1, 1, 1.5)).values())
        self.assertEqual([e[1] for e in events], [1, 2, 3, 2, 1, 0, 1, 2])
        np.testing.assert_allclose([e[3][2] for e in events], [.5, 1., 1.5, 1., .5, 0., .5, 1.])
        self.assertFalse(any(e[3][1] for e in events))

    def test_empty_slots_and_matched_sector_pool_controls(self):
        p = panel()
        p.closes[1, 1] = 98.
        for vehicle, expected in [('leaders', [0., 0., .25]),
                                  ('sector', [.25, 0., 0.]),
                                  ('pool', [0., .125, .125])]:
            actual = plans(p, 1, 2, Rule(1, 2, 1.5, vehicle))[2][3]
            np.testing.assert_allclose(actual, expected)
        rule = Rule(1, 1, 1.5)
        self.assertFalse(plans(p, 1, 2, rule, exclude='A')[2][3].any())
        reverted = plans(p, 1, 2, rule, skip=(p.days[2], p.days[2]))[2][3]
        np.testing.assert_allclose(reverted, [.5, 0., 0.])


class TestExecution(unittest.TestCase):
    def test_repeated_partial_sales_do_not_leave_phantom_inventory(self):
        p = panel(25)
        p.members[2:, 1:] = False
        p.opens[-1, 2] = p.closes[-1, 2] = np.nan
        book = replay(p, p.days[1], p.days[-1], Rule(1, 1, 1., fill='half'),
                      (0., 0.), seed=3300.)
        losses = [r for r in book['rows'] if r['writeoff']]
        self.assertEqual(len(losses), 1)
        self.assertLess(losses[0]['writeoff'], np.spacing(3300.))
        self.assertEqual(book['gross'][-1], 0.)
        self.assertAlmostEqual(book['nav'][-1], book['rows'][-1]['cash'])

    def test_preclose_sizing_gap_prefix_and_delay(self):
        p = panel(2)
        p.opens[2, 2], p.closes[2, 2] = 132., 198.
        p.opens[3, 2] = 120.
        def run(end, delay=0):
            return replay(p, p.days[1], p.days[end], Rule(1, 1, 1.5, delay=delay),
                          (0., 0.), seed=1100.)
        short = run(2)
        order = short['orders'][0]
        self.assertEqual((order['signal'], order['day']), (p.days[1], p.days[2]))
        self.assertAlmostEqual(order['filled']['A'], 5 * 132.)
        self.assertAlmostEqual(short['nav'][-1], 1100 + 5 * (198 - 132))
        delayed = run(3, 1)
        self.assertEqual(delayed['nav'][1], 1100.)
        self.assertEqual(delayed['orders'][0]['signal'], p.days[1])
        self.assertAlmostEqual(delayed['orders'][0]['filled']['A'], 5 * 120.)
        p.closes[3:, 1:] *= 2.
        p.members[3:, 2] = False
        full = run(-1)
        self.assertEqual(full['orders'][0], order)
        np.testing.assert_array_equal(full['nav'][:2], short['nav'])

    def test_removal_only_exits_after_it_is_observable(self):
        p = panel(2)
        p.members[2:, 2] = False
        book = replay(p, p.days[1], p.days[3], Rule(1, 1, 1.5), (0., 0.), seed=1100.)
        enter, leave = book['orders']
        self.assertEqual(enter['filled'], {'A': 500.})
        self.assertEqual(leave['signal'], p.days[2])
        self.assertEqual(leave['filled'], {'A': -500.})
        self.assertEqual(book['gross'][-1], 0.)

    def test_old_inventory_is_not_spendable_before_a_confirmed_sale(self):
        for mode, sold, buy in [('all', 100., 99. / 1.01), ('half', 50., 49.5 / 1.01),
                                ('blocked', 0., 0.), ('buy_first', 100., 0.)]:
            old = np.array([100., 0.])
            trades, fee, clipped = execute(old, np.array([0., 150.]), 100., 1., .01, mode)
            np.testing.assert_allclose(trades, [-sold, buy])
            self.assertAlmostEqual(fee, .01 * (sold + buy))
            self.assertLessEqual((old + trades).sum(), 100. - fee + 1e-10)
            self.assertGreater(clipped, 0.)

    def test_removal_does_not_assume_sell_fills(self):
        p = panel(2)
        p.members[2:, 2] = False
        book = replay(p, p.days[1], p.days[5], Rule(1, 1, 1., fill='blocked'),
                      (0., 0.), seed=3300.)
        rotation = book['orders'][-1]
        self.assertIn('removed', rotation['reason'])
        self.assertAlmostEqual(rotation['remaining']['A'], -1000.)
        self.assertAlmostEqual(rotation['close_weights']['A'], 1000. / 3300.)
        self.assertEqual(set(rotation['filled']), {'B'})
        self.assertLessEqual(book['rows'][-1]['open_gross'], 1.)

    def test_fees_debt_elapsed_calendar_days_and_conservation(self):
        p = panel(2)
        p.closes[:, 0] = p.opens[:, 0] = 100.
        book = replay(p, p.days[1], p.days[3], Rule(1, 1, 1.5, 'passive'),
                      (.001, .365), seed=1000.)
        entry, hold = book['rows']
        self.assertAlmostEqual(entry['fee'], 1.5)
        self.assertAlmostEqual(entry['interest'], 0.)
        self.assertAlmostEqual(entry['open_gross'], 1500. / 998.5)
        self.assertAlmostEqual(hold['interest'], 501.5 * .365 * 3 / 365)
        self.assertAlmostEqual(hold['nav'], 998.5 - hold['interest'])
        self.assertAlmostEqual(hold['gross'], 1500. / hold['nav'])
        self.assertAlmostEqual(hold['guard'], 1. - .51 * hold['gross'])
        for row in book['rows']:
            self.assertAlmostEqual(row['error'], 0.)

    def test_leverage_drift_cut_and_unpriced_positions(self):
        p = panel(2)
        p.closes[:, 0] = p.opens[:, 0] = 100.
        p.closes[2:4, 0] = p.opens[3, 0] = 75.
        def run():
            return replay(p, p.days[1], p.days[3], Rule(1, 1, 1.5, 'passive'),
                          (0., 0.), seed=1000.)
        book = run()
        np.testing.assert_allclose(book['gross'], [0., 1.8, 1.5])
        self.assertIn('cap', book['orders'][1]['reason'])
        for array, index, bad in [(p.opens, 2, np.nan), (p.closes, 2, np.nan),
                                  (p.opens, 3, np.nan), (p.opens, 3, 0.)]:
            saved = array[index, 0]
            array[index, 0] = bad
            with self.assertRaises(ValueError):
                run()
            array[index, 0] = saved

    def test_open_gap_cap_includes_sale_fees(self):
        p = panel(2)
        p.closes[:, 0] = p.opens[:, 0] = 100.
        p.closes[3, 0] = p.opens[3, 0] = 65.
        book = replay(p, p.days[1], p.days[3], Rule(1, 1, 1.7, 'passive'),
                      (.004, 0.), seed=1000.)
        self.assertAlmostEqual(book['rows'][0]['open_gross'], 1.7)
        self.assertAlmostEqual(book['rows'][1]['open_gross'], 1.7)
        self.assertIn('cap', book['orders'][-1]['reason'])
        self.assertGreater(book['rows'][1]['fee'], 0.)
