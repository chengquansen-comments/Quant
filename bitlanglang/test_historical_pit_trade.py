#!/usr/bin/env python3
"""PIT backtest guardrails — no off-list coins, hard gates conjunctive, chronological inventory."""
import datetime as dt, unittest
from unittest.mock import patch
import historical_pit_trade_v1 as t
import historical_pit_universe_v1 as pit
def kline(d,c=100):
 return {"t":pit.dayts(d),"o":c,"h":c*1.01,"l":c*.99,"c":c,"v":100}
class PitTradesTests(unittest.TestCase):
 def setUp(self):self.d=dt.date(2025,10,1)
 def test_only_original_raw_top10_and_three_gates_can_be_traded(self):
  approved={"market_spring_summer_proxy":True,"hard1_good_daily_structure":True,
            "hard2_first_wave_volume":True,"hard3_relative_strength":True,"qualified_research_proxy":True}
  denied=dict(approved,hard1_good_daily_structure=False,qualified_research_proxy=False)
  r={"snapshots":[{"as_of_utc":"2025-10-02T00:00:00+00:00",
     "original_market_top10":[{"symbol":"AUSDT","rank":1,"leader_gate":approved},
                              {"symbol":"BUSDT","rank":2,"leader_gate":denied}],
     "watchlist":[{"symbol":"AUSDT","rank_at_admission":1,"admission_day":"2025-10-01",
                   "admission_as_of_utc":"2025-10-02T00:00:00+00:00",
                   "market_temperature_pass_on_day":True}]}]}
  data={pit.dayts(self.d-dt.timedelta(days=i)):kline(self.d-dt.timedelta(days=i)) for i in range(90)}
  def load(sym):return data
  with patch.object(t.old,"three_setups",return_value=[("BUY2_PULLBACK",20,110,95)]):
   found,s=t.eligible_signals(r,load)
  self.assertEqual(len(found),1)
  self.assertEqual(found[0]["symbol"],"AUSDT")
  self.assertEqual(s["raw_topten_member_days"],2)
  self.assertEqual(s["failed_hard_gates"],1)
 def test_prior_admitted_coin_is_eligible_even_when_no_longer_top10(self):
  passed={"market_spring_summer_proxy":True,"hard1_good_daily_structure":True,
          "hard2_first_wave_volume":True,"hard3_relative_strength":True,"qualified_research_proxy":True}
  adm={"symbol":"DELISTUSDT","rank_at_admission":1,"admission_day":"2025-09-30",
       "admission_as_of_utc":"2025-10-01T00:00:00+00:00","market_temperature_pass_on_day":True}
  manifest={"warmup_snapshots":[{"as_of_utc":"2025-10-01T00:00:00+00:00",
                                 "original_market_top10":[{"symbol":"DELISTUSDT","rank":1,"leader_gate":passed}]}],
            "snapshots":[{"as_of_utc":"2025-10-02T00:00:00+00:00",
                          "original_market_top10":[{"symbol":"OTHERUSDT","rank":1,"leader_gate":dict(passed,qualified_research_proxy=False)}],
                          "watchlist":[adm]}]}
  history={pit.dayts(self.d-dt.timedelta(days=i)):kline(self.d-dt.timedelta(days=i)) for i in range(90)}
  with patch.object(t.old,"three_setups",return_value=[("BUY2_PULLBACK",20,110,95)]):
   found,counts=t.eligible_signals(manifest,lambda s:history)
  self.assertEqual(len(found),1)
  self.assertEqual(found[0]["symbol"],"DELISTUSDT")
  self.assertEqual(counts["watchlist_member_days"],1)
 def test_no_current_coin_list_in_pit_execution(self):
  with self.assertRaises(ValueError):
   t.pit.hard_gates([kline(self.d)],[kline(self.d-dt.timedelta(days=1))])
 def test_earliest_real_entry_blocks_other_entries_until_exit(self):
  base=pit.dayts(self.d)
  def cand(sym,offset):
   return {"symbol":sym,"day":str(self.d),"rank":1,"pattern_types":["BUY1_RETEST"],
           "entry":{"ts":base+offset*86400000,"entry":100,"stop":98,"low":99},
           "tp1":104,"tp2":108}
  cs=[cand("AUSDT",0),cand("BUSDT",1),cand("CUSDT",4)]
  def fake_exit(sym,e,*args):
   return .02,[{"ts":e["ts"]+2*86400000,"what":"TIME_EXIT"}],True
  with patch.object(t.old,"exit_trade",side_effect=fake_exit):
   result=t.fill(cs,self.d+dt.timedelta(days=8))
  self.assertEqual(result["completed_trades"],2)
  self.assertEqual([x["symbol"] for x in result["trades"]],["AUSDT","CUSDT"])
  self.assertEqual(result["failures"]["position_is_open"],1)
if __name__=="__main__":unittest.main()
