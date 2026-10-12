#!/usr/bin/env python3
"""Deterministic tests. Synthetic examples are NOT historical performance."""
import datetime as dt
import unittest
import historical_backtest_v2 as h

def bars(n=100,start=dt.date(2025,1,1)):
    out=[]
    for i in range(n):
        day=str(start+dt.timedelta(days=i))
        out.append({"day":day,"open":100.0,"high":101.0,"low":99.0,"close":100.0,"volume":100.0})
    return out

def trade_fixture():
    a=bars(100)
    a[65].update(open=100,high=111,low=99,close=110)
    a[66].update(open=110,high=113,low=109,close=112)
    a[67].update(open=112,high=113,low=89,close=90)
    a[68].update(open=88,high=101,low=87,close=100)
    return a

class ResearchTests(unittest.TestCase):
    def test_no_intraday_execution_or_lookahead(self):
        a=trade_fixture()
        x,curve,trades=h.simulate(a,a[60]["day"],a[69]["day"])
        self.assertGreaterEqual(len(trades),1)
        first=trades[0]
        self.assertEqual(first["entry_signal_day"],a[65]["day"])
        self.assertEqual(first["entry_day"],a[66]["day"])
        self.assertEqual(first["entry_price"],110)
        self.assertEqual(first["exit_signal_day"],a[67]["day"])
        self.assertEqual(first["exit_day"],a[68]["day"])
        self.assertEqual(first["exit_price"],88)
    def test_future_edit_cannot_change_past_actions(self):
        a=trade_fixture()
        old,curve,t=h.simulate(a,a[60]["day"],a[69]["day"])
        a[80].update(open=2000,high=2100,low=1000,close=1500)
        new,curve2,t2=h.simulate(a,a[60]["day"],a[69]["day"])
        self.assertEqual(t,t2);self.assertEqual(curve,curve2)
    def test_cost_is_adverse(self):
        a=trade_fixture()
        cheap,_,_=h.simulate(a,a[60]["day"],a[69]["day"],cost_bps=10)
        dear,_,_=h.simulate(a,a[60]["day"],a[69]["day"],cost_bps=50)
        self.assertLess(dear["return_pct"],cheap["return_pct"])
    def test_flat_market_is_cash_only(self):
        a=bars()
        report,curve,trades=h.simulate(a,a[60]["day"],a[-1]["day"])
        self.assertEqual(report["completed_trades"],0)
        self.assertEqual(report["return_pct"],0)
        self.assertEqual(report["exposure_pct"],0)
    def test_drawdown_and_loss_ledger(self):
        a=trade_fixture()
        result,curve,trades=h.simulate(a,a[60]["day"],a[69]["day"])
        self.assertLess(result["return_pct"],0)
        self.assertLess(result["max_drawdown_pct"],0)
        self.assertAlmostEqual(result["end_nav"],curve[-1]["nav"],places=6)
    def test_period_end_forces_liquidation_without_leakage(self):
        a=bars(100,dt.date(2025,11,1))
        a[59].update(open=100,high=111,low=99,close=110)
        a[60].update(open=110,high=112,low=108,close=111)
        e,curve,trades=h.simulate(a,"2025-11-01","2025-12-31")
        self.assertTrue(trades)
        self.assertEqual(trades[-1]["exit_reason"],"FORCED_PERIOD_CLOSE")
        self.assertEqual(trades[-1]["exit_day"],"2025-12-31")
        self.assertTrue(all(x["day"]<"2026-01-01" for x in curve))
    def test_missing_day_rejected(self):
        a=bars(1220)
        del a[77]
        with self.assertRaisesRegex(ValueError,"Missing"):
            h.valid(a)
    def test_bad_ohlc_rejected(self):
        a=bars(1220)
        a[70]["low"]=200
        with self.assertRaisesRegex(ValueError,"Invalid OHLC"):
            h.valid(a)
    def test_buy_hold_cost_sensitivity(self):
        a=bars()
        cheap=h.buy_hold(a,a[60]["day"],a[-1]["day"],10)
        expensive=h.buy_hold(a,a[60]["day"],a[-1]["day"],50)
        self.assertLess(expensive["return_pct"],cheap["return_pct"])
    def test_rule_uses_present_not_tomorrow(self):
        a=trade_fixture()
        expected=h.rule(a,65)
        a[66].update(open=9999,high=10000,low=999,close=2000)
        self.assertEqual(expected,h.rule(a,65))
if __name__=="__main__":
    unittest.main()
