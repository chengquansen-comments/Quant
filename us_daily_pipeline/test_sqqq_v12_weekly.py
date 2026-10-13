"""SOXS-v1.9 parity tests for SQQQ weekly asymmetric shorts. Synthetic bars."""
import datetime as dt
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import sqqq_v12_weekly as m


def fixture(weekly_prices, start='2023-01-03'):
    import exchange_calendars as xc
    cal=xc.get_calendar('XNYS')
    first=dt.date.fromisoformat(start)
    last=first + dt.timedelta(days=7*len(weekly_prices)+7)
    days=[x.date() for x in cal.sessions_in_range(first.isoformat(),last.isoformat())]
    bars=[]
    for day in days:
        monday=day-dt.timedelta(days=day.weekday())
        idx=(monday-(first-dt.timedelta(days=first.weekday()))).days//7
        if idx>=len(weekly_prices):break
        price=weekly_prices[idx]
        bars.append({'date':day,'SQQQ':price,'SQQQ_close':price,
                     'QQQ':100.,'QQQ_close':100.})
    return bars


class WeeklyRuleTests(unittest.TestCase):
    def test_exact_soxs_v19_entry_rules(self):
        self.assertFalse(m.risk_enter([100.]*8))
        self.assertTrue(m.risk_enter([100.]*8+[116.]))
        self.assertTrue(m.risk_enter([100.]*7+[110.,126.]))
        self.assertFalse(m.risk_enter([100.]*7+[108.,114.]))
        self.assertEqual(m.risk_early([100.]*7+[130.]),True)
        self.assertEqual(m.risk_early([100.]*7+[130.01]),False)

    def test_only_week_close_next_session_open_no_daily_rebalance(self):
        bars=fixture([100.]*10+[97.,94.,91.,88.,85.,82.])
        path,audit,ledger,weeks,_=m.simulate(bars,borrow_pct=0,trend_risk=False)
        self.assertGreaterEqual(audit['refills'],1)
        self.assertEqual(ledger[0]['action'],'INITIAL_SHORT')
        for row in ledger:
            if row['action']=='REFILL':
                self.assertGreater(row['shares_delta'],0)
                self.assertGreater(row['execution_open'],row['signal_week_close'])
                self.assertEqual(dt.date.fromisoformat(row['execution_open']).weekday(),0)
        self.assertFalse(any(r['action']=='RISK_REDUCE' for r in ledger))
        self.assertFalse(any(r['action']=='SYMMETRIC_REBALANCE' for r in ledger))

    def test_price_rise_may_raise_actual_exposure_without_buyback(self):
        bars=fixture([100.]*10+[105.]*5)
        _,audit,ledger,weeks,exposure=m.simulate(bars,trend_risk=True)
        self.assertFalse(any(x['shares_delta']<0 for x in ledger
                             if x['action']!='TERMINAL_LIQUIDATION_RESEARCH_ONLY'))
        self.assertGreater(audit['max_actual_short_exposure'],m.REFERENCE_TARGET)
        self.assertGreater(audit['weekly_positive_nonrisk_untouched_count'],0)

    def test_risk_fraction_phase_exit_and_one_full_week_cooldown(self):
        prices=[100.]*10+[117.,160.,125.,125.,125.,125.,124.,123.]
        _,audit,ledger,weeks,_=m.simulate(fixture(prices),borrow_pct=0,trend_risk=True)
        reductions=[r for r in ledger if r['action']=='RISK_REDUCE']
        self.assertEqual(len(reductions),2)
        self.assertAlmostEqual(reductions[0]['shares_delta'] / ledger[0]['shares_delta'],-.025,places=9)
        self.assertAlmostEqual(reductions[1]['shares_delta'] /
                               (ledger[0]['shares_delta']+reductions[0]['shares_delta']),-.05,places=9)
        self.assertEqual(audit['risk_entries'],1)
        self.assertEqual(audit['risk_exits'],1)
        restores=[x for x in ledger if x['action']=='RESTORE']
        self.assertEqual(len(restores),1)
        exit_day=next(x['week_close'] for x in weeks if x['risk_exited'])
        observing=[x for x in weeks if x['week_close']>exit_day][0]
        self.assertEqual(restores[0]['signal_week_close'],observing['week_close'])
        self.assertGreater(restores[0]['execution_open'],observing['week_close'])
        self.assertEqual(restores[0]['execution_open_price'],125.)

    def test_restoration_requires_fifteen_percent_and_cancels_new_risk(self):
        _,a,ledger,_,_=m.simulate(fixture([100.]*10+[117.,128.,118.,118.,118.,118.]),
                                   trend_risk=True)
        self.assertEqual(a['risk_entries'],1)
        self.assertEqual(a['risk_exits'],1)
        self.assertFalse(any(r['action']=='RESTORE' for r in ledger))
        _,a,ledger,_,_=m.simulate(fixture([100.]*10+[117.,128.,96.,117.,130.,135.,135.]),
                                   trend_risk=True)
        self.assertGreaterEqual(a['risk_entries'],2)
        self.assertFalse(any(r['action']=='RESTORE' for r in ledger))

    def test_future_open_changes_fill_not_prior_week_share_delta(self):
        bars=fixture([100.]*10+[95.,90.,85.,80.])
        _,_,ledger,_,_=m.simulate(bars,trend_risk=False)
        entry=next(x for x in ledger if x['action']=='REFILL')
        later_day=dt.date.fromisoformat(entry['execution_open'])
        changed=[dict(b) for b in bars]
        for b in changed:
            if b['date']==later_day:b['SQQQ']*=1.075
        _,_,newledger,_,_=m.simulate(changed,trend_risk=False)
        equivalent=next(x for x in newledger if x['action']=='REFILL')
        self.assertEqual(entry['signal_week_close'],equivalent['signal_week_close'])
        self.assertAlmostEqual(entry['shares_delta'],equivalent['shares_delta'],places=12)
        self.assertNotEqual(entry['fee'],equivalent['fee'])

    def test_weekly_holiday_friday_can_be_thursday(self):
        bars=fixture([100.]*13,start='2024-03-04')
        ends=m.full_week_endpoints(bars)
        dates={bars[i]['date'].isoformat() for i in ends}
        self.assertIn('2024-03-28',dates)
        self.assertNotIn('2024-03-29',dates)

    def test_fee_and_borrow_pressure_and_baseline_ablation(self):
        bars=fixture([100.]*12+[103.]*10)
        a,_,_,_,_=m.simulate(bars,borrow_pct=0,trend_risk=False)
        b,audit,_,_,_=m.simulate(bars,borrow_pct=5,trend_risk=False)
        self.assertLess(b[-1][1],a[-1][1])
        self.assertFalse(audit['orders_enabled'])

    def test_ruin_is_absorbing_and_stops_trading(self):
        path,a,ledger,_,_=m.simulate(fixture([100.]*10+[3000.,3000.,3000.]),
                                      borrow_pct=0,trend_risk=False)
        self.assertTrue(a['ruin'])
        self.assertEqual(path[-1][1],0)
        self.assertFalse(any(x['action']=='REFILL' for x in ledger))

    def test_no_bidirectional_daily_v1_or_order_enablement(self):
        self.assertEqual(m.REFERENCE_TARGET,.625)
        self.assertEqual(m.EARLY_RISK,(.025,.05,.075))
        self.assertEqual(m.LATE_RISK,(0,.025,.05))
        self.assertEqual(m.FEE_BPS,3.6)
        self.assertEqual(m.RESTORE_SLIPPAGE_BPS,25.)


if __name__=='__main__':unittest.main()
