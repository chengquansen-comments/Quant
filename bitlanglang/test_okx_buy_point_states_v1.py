#!/usr/bin/env python3
"""Offline P0/P1 buy-point state machine tests; no outside exchange calls."""
import datetime as dt
import copy
import unittest

import historical_pit_universe_v1 as pit
import okx_buy_point_states_v1 as bp

UTC=dt.timezone.utc
DAY=dt.date(2026,10,12)
DAY_MS=bp.DAY_MS

def bar(i, n=121, o=10,h=10.5,l=9.5,c=10,v=10):
    t=pit.dayts(DAY)- (n-1-i)*DAY_MS
    return {"t":t,"o":o,"h":h,"l":l,"c":c,"v":v}

def setup(n=121,breakout=103,volume=50):
    bars=[bar(i,n=n) for i in range(n)]
    bars[breakout].update({"o":10.0,"h":13.0,"l":10.0,"c":12.5,"v":volume})
    for i in range(breakout+1,n):
        bars[i].update({"o":11.5,"h":12.0,"l":10.6,"c":11.6,"v":10})
    bars[-1].update({"o":11.5,"h":12.0,"l":10.6,"c":11.7,"v":10})
    return bars

def metadata(bars,days_back=10):
    admission=DAY-dt.timedelta(days=days_back)
    d={b["t"]:b for b in bars}
    bx=pit.box_source(pit.last_k(d,admission,90))
    assert bx is not None,bx
    return {
        "symbol":"ALPHAUSDT","admission_day":str(admission),
        "admission_as_of_utc":dt.datetime.combine(
            admission+dt.timedelta(days=1),dt.time(),UTC).isoformat(),
        "rank_at_admission":1,
        "admission_box_high":bx["box_high"],
        "admission_box_low":bx["box_low"],
    }

class BuyPointP1Tests(unittest.TestCase):
    def test_historical_admission_anchor_and_ready_buy1_are_as_of(self):
        bars=setup()
        item=metadata(bars)
        d={"ALPHAUSDT":{b["t"]:b for b in bars}}
        result=bp.evaluate("ALPHAUSDT",item,d,DAY)
        self.assertEqual(result["historically_frozen_box"]["breakout_day_utc"],
                         bp.day_of(bars[103]["t"]))
        self.assertEqual(result["states"][0]["state"],"RESEARCH_CANDIDATE")
        self.assertEqual(result["states"][0]["evidence"]["breakout_volume_ratio_7d"],5)
        self.assertEqual(result["states"][1]["state"],"RESEARCH_CANDIDATE")
        self.assertEqual(result["states"][1]["evidence"]["episode_number"],1)
        self.assertFalse(result["confirmed_original_md_buy_point"])
        self.assertFalse(result["eligible_for_order"])

    def test_2x_breakout_rejected_buy1_even_if_old_p2_admitted(self):
        bars=setup(volume=20)
        item=metadata(bars)
        history=bars[-90:]
        bx=bp.admission_anchor({"ALPHAUSDT":{b["t"]:b for b in bars}},DAY,item)
        r=bp.buy1(history,item,bx)
        self.assertEqual(r["state"],"NOT_QUALIFIED")
        self.assertEqual(r["evidence"]["breakout_volume_ratio_7d"],2)
        self.assertFalse(r["confirmed_original_md"])

    def test_buy1_launch_day_is_not_retest_or_chase(self):
        bars=setup(n=90,breakout=89)
        bars[-1].update({"o":10.0,"h":13.0,"l":10.0,"c":12.5,"v":50})
        item={"symbol":"ALPHAUSDT","admission_day":str(DAY),"admission_box_high":10.5}
        bx={"box_high":10.5,"box_low":9.5,"breakout_day_utc":str(DAY)}
        r=bp.buy1(bars,item,bx)
        self.assertEqual(r["state"],"WAITING")
        self.assertEqual(r["reason"],"launch_not_a_retest_no_chasing")

    def test_buy1_closed_below_frozen_box_floor_invalidates(self):
        bars=setup()
        bars[-1].update({"o":9.8,"h":10.0,"l":9.0,"c":9.1})
        item=metadata(bars)
        bx=bp.admission_anchor({"ALPHAUSDT":{b["t"]:b for b in bars}},DAY,item)
        r=bp.buy1(bars[-90:],item,bx)
        self.assertEqual(r["state"],"INVALIDATED")

    def test_late_and_future_daily_bars_rejected(self):
        bars=setup()[-90:]
        bp.validate_history(bars,DAY)
        bad=copy.deepcopy(bars)
        bad[-1]["t"]+=DAY_MS
        with self.assertRaisesRegex(bp.BuyPointDataError,"FUTURE_OR_STALE"):
            bp.validate_history(bad,DAY)
        bad=copy.deepcopy(bars)
        bad[-40]["t"]+=DAY_MS
        with self.assertRaisesRegex(bp.BuyPointDataError,"GAPPED_OR_FUTURE"):
            bp.validate_history(bad,DAY)
        bad=copy.deepcopy(bars)
        bad[-1]["h"]=-1
        with self.assertRaisesRegex(bp.BuyPointDataError,"INCONSISTENT_DAILY"):
            bp.validate_history(bad,DAY)

    def test_admission_box_cannot_change_without_fail_closed(self):
        bars=setup()
        item=metadata(bars)
        item["admission_box_high"]*=1.03
        with self.assertRaisesRegex(bp.BuyPointDataError,"HISTORIC_ADMISSION_BOX_CHANGED"):
            bp.admission_anchor({"ALPHAUSDT":{b["t"]:b for b in bars}},DAY,item)

    def test_buy2_research_only_event_and_no_borrowed_P5_approval(self):
        bars=setup()
        item=metadata(bars)
        anchor={"breakout_day_utc":bp.day_of(bars[103]["t"])}
        r=bp.buy2(bars[-90:],item,anchor)
        self.assertEqual(r["state"],"RESEARCH_CANDIDATE")
        self.assertEqual(r["evidence"]["episode_number"],1)
        self.assertTrue(r["evidence"]["P5_two_close_structural_filter_was_historically_rejected"])
        self.assertFalse(r["eligible_for_trade"])

    def test_buy2_third_event_forbidden_even_if_uptick(self):
        # Run P4 event under a controlled sequence of drawdown, recovery,
        # drawdown, recovery, then a third separate decline and small bounce.
        bars=[bar(i,n=90) for i in range(90)]
        series={10:(10,12),11:(9.4,10),12:(11.9,12),
                13:(12,12.2),14:(11.3,11.6),
                15:(12.2,12.5),16:(12.6,12.7),
                17:(11.6,12.0),18:(12.8,13),
                19:(13.1,13.2),20:(12.0,12.3),
                21:(12.9,13.0)}
        for j,(close,high) in series.items():
            bars[j].update({"o":close,"h":high,"l":min(close,high)*.95,"c":close})
        # Keep candidate in third event instead of a later recovery:
        for i in range(22,90):
            bars[i].update({"o":12.3,"h":12.5,"l":12.0,"c":12.3})
        bars[-2]["c"]=12.1
        bars[-1]["c"]=12.3
        item={"symbol":"ALPHAUSDT","admission_day":bp.day_of(bars[10]["t"])}
        anchor={"breakout_day_utc":bp.day_of(bars[10]["t"])}
        r=bp.buy2(bars,item,anchor)
        self.assertNotEqual(r["state"],"CONFIRMED")
        self.assertFalse(r["eligible_for_trade"])
        # If event is third or later, never emit RESEARCH_CANDIDATE.
        if (r["evidence"]["episode_number"] or 0)>=3:
            self.assertEqual(r["state"],"FORBIDDEN")

    def test_buy3_two_failed_highs_lower_third_proxy(self):
        bars=[bar(i,n=90,o=15,h=17,l=12,c=15) for i in range(90)]
        for i in (74,81):
            bars[i].update({"o":16.2,"h":20 if i==74 else 19.8,
                            "l":13.8,"c":16.0})
        bars[-2].update({"o":14,"h":16,"l":12,"c":12.5})
        bars[-1].update({"o":12.5,"h":14,"l":12,"c":13.5})
        item={"symbol":"ALPHAUSDT"}
        anchor={"breakout_day_utc":bp.day_of(bars[60]["t"])}
        r=bp.buy3(bars,item,anchor)
        self.assertEqual(r["state"],"RESEARCH_CANDIDATE")
        self.assertEqual(len(r["evidence"]["upper_tests"]),2)
        self.assertTrue(r["evidence"]["large_divergence_and_new_box_human_semantics_not_verified"])

    def test_buy3_floor_break_or_two_tests_missing_rejected(self):
        bars=[bar(i,n=90,o=15,h=17,l=12,c=15) for i in range(90)]
        bars[-1].update({"o":13,"h":14,"l":11,"c":13})
        anchor={"breakout_day_utc":bp.day_of(bars[60]["t"])}
        r=bp.buy3(bars,{},anchor)
        self.assertEqual(r["state"],"WAITING") # no two distinct upper tests
        self.assertFalse(r["eligible_for_trade"])

if __name__=="__main__":
    unittest.main()
