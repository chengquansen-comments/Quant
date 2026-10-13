#!/usr/bin/env python3
"""Offline regression for layered C report; never calls exchanges."""
import unittest
import paper_engine as eng
import paper_layered_report as layers
import paper_report_runtime as runtime

class DecisionReportTests(unittest.TestCase):
    def test_missing_daily_is_explicit_no_trade(self):
        report=runtime.build(eng.fresh_state(10000))
        self.assertFalse(report["complete"])
        self.assertIn("NO TRADE",runtime.render(report))
    def test_three_gates_independent_and_unknown_evidence(self):
        g={"hard1_good_daily_structure":True,"hard2_first_wave_volume":True,
           "hard3_relative_strength":False,"hard3_btc_down_days":4,
           "hard3_median_relative_pct":-0.8,
           "hard1_box_evidence":{"box_days":14},
           "hard1_overhead_evidence":{"upside_distance_pct":12.},
           "market_spring_summer_proxy":False}
        snap={"as_of_utc":"2026-10-13T00:00:00+00:00",
              "original_market_top10":[
                {"symbol":"AAAUSDT","pct_utc_24h_close_to_close":8.2,"leader_gate":g},
                {"symbol":"NEWUSDT","pct_utc_24h_close_to_close":6.1,
                 "leader_gate":{"reason":"original_top10_has_less_than_90_complete_daily_bars_no_replacement"}}],
              "watchlist":[]}
        result=layers.layered(snap)
        a,b=result["leaders"]
        self.assertEqual(a["structure"],"通过")
        self.assertEqual(a["first_wave"],"证据不足")
        self.assertEqual(a["relative_strength"],"不通过")
        self.assertEqual(a["qualification"],"不通过")
        self.assertEqual(b["qualification"],"证据不足")
        self.assertFalse(result["allow_new_long"])
        self.assertIn("AAAUSDT",layers.markdown(result))
    def test_structured_daily_and_5m_dict_render(self):
        state=eng.fresh_state()
        state["snapshot"]={"as_of_utc":"2026-10-13T00:00:00+00:00",
                           "original_market_top10":[],"watchlist":[]}
        state["signals"]={"ABCUSDT":{"pattern_types":["BUY1_BREAKOUT"],"day":"2026-10-12"}}
        report=runtime.build(state)
        self.assertTrue(report["complete"])
        rendered=runtime.render(report)
        self.assertIn("BUY1_BREAKOUT",rendered)
        self.assertIn("## G.",rendered)

if __name__=="__main__":
    unittest.main()
