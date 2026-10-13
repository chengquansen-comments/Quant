#!/usr/bin/env python3
"""P3 read-only swap 90d/5m mark risk geometry acceptance."""
import datetime as dt
import unittest

import okx_p3_risk_audit_v1 as p3

UTC=dt.timezone.utc
DAY=dt.date(2026,10,12)
BASE=int(dt.datetime(2026,10,13,4,0,tzinfo=UTC).timestamp()*1000)
DAY0=int(dt.datetime.combine(DAY,dt.time(),UTC).timestamp()*1000)

def daily(two=True):
    out=[]
    for i in range(90):
        h = 12 if i==25 else (14 if i==48 and two else 10.5)
        out.append({"t":DAY0-(89-i)*p3.DAY_MS,
                    "o":10.,"h":h,"l":9.,"c":10.,"v":100.})
    return out

def candles():
    # Correct frozen 7-bar low + 3 non-lower lows + distinct bullish close.
    items=[
        (10.2,10.5,10.0,10.3),
        (10.2,10.5,9.8,10.3),
        (9.8,10.2,9.5,9.9),
        (9.9,10.3,9.6,10.1),
        (10.1,10.4,9.7,10.2),
        (10.2,10.5,9.8,10.3),
        (10.4,11.6,10.0,11.5),
        (10.,10.7,9.8,10.3)
    ]
    trade=[{"t":BASE+i*p3.FIVE_MS,"o":o,"h":h,"l":l,"c":c,"v":100}
           for i,(o,h,l,c) in enumerate(items)]
    mark=dict(trade[-1]);mark["o"]=10.01
    return trade[:7],trade[-1],mark

def run(daily_rows=None,first7=None,next_trade=None,mark=None,
        symbol="ALPHAUSDT",inst="ALPHA-USDT-SWAP"):
    t,n,m=candles()
    return p3.audit(symbol,inst,first7 or t,next_trade or n,mark or m,
                    daily_rows if daily_rows is not None else daily(),DAY)

class RiskGeometryTests(unittest.TestCase):
    def test_genuine_two_swap_resistances_and_3r_reference_only(self):
        r=run()
        self.assertEqual(r["status"],"HISTORICAL_RISK_GEOMETRY_PASS_NOT_EXECUTABLE")
        self.assertEqual(r["next_closed_bar_open_reference"],10.)
        self.assertAlmostEqual(r["next_closed_bar_mark_open_reference"],10.01)
        self.assertAlmostEqual(r["mark_trigger_stop_reference"],9.5*(1-.0075))
        self.assertEqual(r["tp1_swap_confirmed_resistance"],12)
        self.assertEqual(r["tp2_swap_confirmed_resistance"],14)
        self.assertGreaterEqual(r["average_gross_r"],3)
        self.assertGreater(r["research_leverage_cap"],1)
        self.assertLessEqual(r["research_leverage_cap"],5)
        self.assertAlmostEqual(r["research_leverage_cap"],min(5,.10/(1-9.5*(1-.0075)/10)),places=5)
        self.assertFalse(r["eligible_for_trade"])
        self.assertFalse(r["mark_stop_order_placed"])
        self.assertFalse(r["actual_order_fill_verified"])
        self.assertTrue(r["next_bar_was_closed_before_risk_audit"])

    def test_missing_second_pressure_rejects(self):
        r=run(daily_rows=daily(two=False))
        self.assertEqual(r["status"],"REJECTED")
        self.assertEqual(r["rejection_reason"],"INSUFFICIENT_TWO_CONFIRMED_SWAP_RESISTANCES")

    def test_two_levels_but_average_r_below_three_rejects(self):
        rows=daily()
        rows[25]["h"]=10.6
        rows[48]["h"]=10.8
        r=run(daily_rows=rows)
        self.assertEqual(r["rejection_reason"],"TWO_LEVEL_AVERAGE_REWARD_RISK_BELOW_3")

    def test_next_unconfirmed_trade_mark_reference_rejected_when_mismatch(self):
        t,n,m=candles()
        m["t"]+=p3.FIVE_MS
        r=run(mark=m)
        self.assertEqual(r["rejection_reason"],"NEXT_BAR_TRADE_MARK_TIMESTAMP_MISMATCH")
        self.assertFalse(r["eligible_for_trade"])

    def test_divergent_swap_mark_and_trade_entry_reference_rejected(self):
        t,n,m=candles()
        m.update({"o":10.3,"h":10.7,"l":9.9,"c":10.4})
        r=run(mark=m)
        self.assertEqual(r["rejection_reason"],"NEXT_BAR_MARK_TRADE_REFERENCE_DIFF_OVER_0_75PCT")

    def test_stop_too_wide_or_beyond_reference_entry(self):
        t,n,m=candles()
        n.update({"o":12,"h":12.5,"l":11.5,"c":12.1})
        m.update({"o":12.01,"h":12.5,"l":11.5,"c":12.1})
        r=run(next_trade=n,mark=m)
        self.assertEqual(r["rejection_reason"],"STOP_DISTANCE_OUTSIDE_FROZEN_RESEARCH_RANGE")

    def test_completed_successor_mark_hit_stop_is_not_risk_pass(self):
        t,n,m=candles()
        m.update({"o":10.01,"h":10.8,"l":9.2,"c":10.3})
        r=run(mark=m)
        self.assertEqual(r["rejection_reason"],
                         "NEXT_CLOSED_BAR_MARK_ALREADY_HIT_REFERENCE_STOP")
        self.assertFalse(r["eligible_for_trade"])

    def test_old_daily_history_cannot_be_used_on_much_later_5m_entry(self):
        t,n,m=candles()
        n["t"]+=2*p3.DAY_MS
        m["t"]+=2*p3.DAY_MS
        t=[dict(x,t=x["t"]+2*p3.DAY_MS) for x in t]
        r=run(first7=t,next_trade=n,mark=m)
        self.assertEqual(r["rejection_reason"],
                         "SWAP_DAILY_NOT_PRE_ENTRY_FULL_DAY_OR_NEXT_5M_WRONG_DAY")

    def test_gap_or_future_daily_invalidates(self):
        rows=daily()
        rows[-1]["t"]+=p3.DAY_MS
        r=run(daily_rows=rows)
        self.assertEqual(r["rejection_reason"],"SWAP_DAILY_HISTORY_INVALID")
        self.assertIn("STALE_OR_FUTURE",r["detail"])
        rows=daily()
        rows.pop(1)
        self.assertEqual(run(daily_rows=rows)["rejection_reason"],"SWAP_DAILY_HISTORY_INVALID")

    def test_contract_mismatch_refused(self):
        r=run(inst="BETA-USDT-SWAP")
        self.assertEqual(r["rejection_reason"],"SWAP_CONTRACT_ID_MISMATCH")

    def test_no_future_daily_high_can_create_tp(self):
        rows=daily(two=False)
        # A future swing high would have helped but is outside the frozen 90.
        self.assertEqual(run(daily_rows=rows)["status"],"REJECTED")
        rows.append({"t":DAY0+p3.DAY_MS,"o":10,"h":15,"l":9,"c":10,"v":100})
        self.assertEqual(run(daily_rows=rows)["rejection_reason"],"SWAP_DAILY_HISTORY_INVALID")

    def test_next_bar_must_be_separate_and_contiguous(self):
        t,n,m=candles()
        n["t"]+=p3.FIVE_MS
        m["t"]+=p3.FIVE_MS
        self.assertEqual(run(next_trade=n,mark=m)["rejection_reason"],
                         "NEXT_BAR_NOT_SEPARATE_CONTIGUOUS_CLOSED_BAR")

if __name__=="__main__":
    unittest.main()
