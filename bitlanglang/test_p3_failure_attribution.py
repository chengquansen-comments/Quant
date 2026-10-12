#!/usr/bin/env python3
"""Offline P3: read-only aggregation / cross-sample failure guards."""
import datetime as dt, unittest, pathlib, tempfile, csv, json
import p3_failure_attribution as m

class P3AttributionTests(unittest.TestCase):
 def test_trade_summary_never_compounds_category_pnl(self):
  rows=[{"pnl":.4},{"pnl":-.2},{"pnl":-.1}]
  s=m.summary(rows)
  self.assertEqual(s["trades"],3)
  self.assertAlmostEqual(s["net_pnl_starting_wealth"],.1)
  self.assertAlmostEqual(s["profit_factor"],4/3,places=4)
 def test_max_negative_streak_uses_exit_order(self):
  e=dt.datetime(2024,1,1)
  rows=[{"entry_utc":str(e+dt.timedelta(days=i)),"exit_utc":str(e+dt.timedelta(days=i)),"exit_time":e+dt.timedelta(days=i),
         "symbol":f"SYM{i}","pnl":p} for i,p in enumerate([.1,-.1,-.2,-.3,.4,-.1])]
  s=m.streak(list(reversed(rows)))
  self.assertEqual(s["max_consecutive_nonpositive"],3)
  self.assertEqual(s["symbols"],["SYM1","SYM2","SYM3"])
 def test_groups_and_repeated_leader_classification(self):
  r=[{"symbol":"ZECUSDT","admission_day":"2026-07-14","signal_day":f"2026-07-{n:02d}",
      "buy_point_label":"BUY2_PULLBACK","pnl":p} for n,p in [(15,-.03),(18,-.04),(22,-.05)]]
  r +=[{"symbol":"SPKUSDT","admission_day":"2026-08-23","signal_day":"2026-09-01",
        "buy_point_label":"BUY2_PULLBACK","pnl":.2}]
  o=m.admission_repeats(r)
  self.assertEqual(len(o),1)
  self.assertEqual(o[0]["trades"],3)
  self.assertAlmostEqual(o[0]["net_pnl_starting_wealth"],-.12)
  self.assertEqual(o[0]["unique_signal_days"],3)
 def test_calendar_year_return_uses_end_of_previous_year(self):
  nav=[{"utc_date":"2024-12-31","total_nav":"1.5"},
       {"utc_date":"2025-01-01","total_nav":"1.4"},
       {"utc_date":"2025-01-02","total_nav":"1.2"}]
  result=m.nav_calendar(nav)
  self.assertAlmostEqual(result["2025"]["calendar_return_pct"],-20.)
  self.assertAlmostEqual(result["2025"]["within_year_max_drawdown_pct"],-20.)
 def test_missing_day_must_fail(self):
  with self.assertRaisesRegex(RuntimeError,"NONCONTIGUOUS"):
   m.nav_calendar([{"utc_date":"2026-05-01","total_nav":"1"},
                   {"utc_date":"2026-05-03","total_nav":"1.2"}])
 def test_admission_proof_must_be_on_original_historical_topten(self):
  t={"symbol":"ALTUSDT","admission_day":"2025-05-01","entry_rank":2}
  root={"warmup_snapshots":[],"snapshots":[
   {"as_of_utc":"2025-05-02T00:00:00+00:00","original_market_top10":[
    {"symbol":"ALTUSDT","rank":2,"leader_gate":{
      "qualified_research_proxy":True,"hard1_good_daily_structure":True,
      "hard2_first_wave_volume":True,"hard3_relative_strength":True,"market_spring_summer_proxy":True}}]}]}
  self.assertEqual(m.admission_provenance([t],root),1)
  root["snapshots"][0]["original_market_top10"][0]["leader_gate"]["hard3_relative_strength"]=False
  with self.assertRaisesRegex(RuntimeError,"THREE_GATE"):
   m.admission_provenance([t],root)
 def test_no_future_buy_point_is_imported_from_mismatched_p1_exit(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);p1=root/"p1";p2=root/"p2";p1.mkdir();p2.mkdir()
   old={"symbol":"ABCUSDT","entry_utc":"2025-04-01T00:05:00+00:00","exit_utc":"2025-04-01T00:20:00+00:00",
        "entry_price":"100","stop_initial":"98","tp1":"104","tp2":"108",
        "admission_day":"2025-03-25","original_rank_at_admission":"3","buy_points":"[\"BUY2_PULLBACK\"]"}
   new={"symbol":"ABCUSDT","historical_signal_day":"2025-03-31",
        "entry_utc":"2025-04-01T00:05:00+00:00","exit_utc":"2025-04-01T00:25:00+00:00",
        "entry_price":"100","initial_stop":"98","admission_day":"2025-03-25",
        "trade_net_pnl":"-.02","leverage":"5","stop_distance_pct_from_entry":"2",
        "sleeve_target":".333","total_wealth_before":"1","total_wealth_after":".98",
        "conservation_delta":"0"}
   for file,row in [(p1/"historical_pit_continuous_trades.csv",old),
                    (p2/"historical_pit_silo_v2_trades.csv",new)]:
    with file.open("w",newline="") as f:
     w=csv.DictWriter(f,fieldnames=list(row));w.writeheader();w.writerow(row)
   with self.assertRaisesRegex(RuntimeError,"EXIT_OR_ADMISSION_MISMATCH"):
    m.enrich(p1,p2)
if __name__=="__main__":unittest.main()
