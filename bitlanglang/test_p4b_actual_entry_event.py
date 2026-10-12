#!/usr/bin/env python3
"""P4b: event consumed ONLY upon opened position; no 5m entry means no lock."""
import datetime as dt,unittest
import p4b_actual_entry_event_backtest as p
import test_p4_pullback_events as t
import historical_pit_silo_v2 as silo
import historical_pit_universe_v1 as pit

class P4bTests(unittest.TestCase):
 def test_retry_same_event_until_first_real_5m_confirmation(self):
  evidence={("ALTUSDT",t.ADM):{"breakout_day":t.ADM,"rank":1}}
  signals=[]
  for i in (3,4,7,10):
   signals.append({"symbol":"ALTUSDT","admission_day":t.ADM,"rank":1,
                   "day":(t.ORIGIN+dt.timedelta(days=i)).isoformat(),
                   "pattern_types":["BUY2_PULLBACK"],"history":t.history(t.DATA[:i+1])})
  accepted,cnts,rej,log=p.gate_entries_only(signals,evidence)
  self.assertEqual(len(accepted),3) # episode1 eligible twice, ep2 once, ep3 never
  self.assertEqual(cnts["P4b_eligible_buy2_daily_candidates"],3)
  self.assertEqual(cnts["P4b_distinct_eligible_event_ids"],2)
  self.assertEqual(cnts["P4b_eligible_repeated_daily_signals"],1)
  self.assertEqual(accepted[0]["pullback_event_id"],accepted[1]["pullback_event_id"])
  self.assertNotEqual(accepted[1]["pullback_event_id"],accepted[2]["pullback_event_id"])
  self.assertEqual(rej["third_or_later_pullback_forbidden"],1)

 def test_same_filled_event_forbidden_on_second_day(self):
  start=dt.date(2025,1,1)
  def ts(day):return pit.dayts(day)
  def candle(day):
   bars=[];marks={}
   for i in range(288):
    stamp=ts(day)+i*300000
    px=97 if i==10 else 100
    x={"t":stamp,"o":px,"h":px+.01,"l":px-.1,"c":px,"v":1}
    bars.append(x);marks[stamp]=x
   return bars,marks
  def order(day,sym,event,number=1):
   return {"symbol":sym,"day":str(day-dt.timedelta(days=1)),"rank":1,
           "admission_day":"2024-12-25","pattern_types":["BUY2_PULLBACK"],
           "entry":{"ts":ts(day)+300000,"entry":100,"stop":98,"low":98/(1-.0075)},
           "tp1":104,"tp2":108,"pullback_event_id":event,"pullback_episode_number":number}
  cs=[order(start,"AAAUSDT","event1"),order(start+dt.timedelta(days=1),"AAAUSDT","event1"),
      order(start+dt.timedelta(days=2),"AAAUSDT","event2",2)]
  out=silo.simulate(cs,start,start+dt.timedelta(days=2),intra=lambda s,d:candle(d),
                    unique_event_on_execution=True)
  self.assertEqual(out["summary"]["closed_trades"],2)
  self.assertEqual(out["summary"]["unique_pullback_events_actually_opened"],2)
  self.assertEqual(out["summary"]["rejections"]["P4_same_event_already_opened"],1)
  self.assertEqual([r["pullback_event_id"] for r in out["trades"]],["event1","event2"])
  self.assertAlmostEqual(sum(float(t["trade_net_pnl"]) for t in out["trades"]),
                         out["summary"]["final_total_wealth"]-1,places=7)

 def test_frozen_p2_default_behavior_is_unchanged_and_optin_flag_does_not_retrofit(self):
  start=dt.date(2025,1,1)
  def candle(sym,day):
   bars=[];marks={}
   for i in range(288):
    k=pit.dayts(day)+i*300000
    px=97 if i==10 else 100
    bar={"t":k,"o":px,"h":px+.01,"l":px-.1,"c":px,"v":1}
    bars.append(bar);marks[k]=bar
   return bars,marks
  a=[{"symbol":"AAAUSDT","day":"2024-12-31","rank":1,
      "admission_day":"2024-12-26","entry":{"ts":pit.dayts(start)+300000,"entry":100,
                                                  "stop":98,"low":98/(1-.0075)},
      "tp1":104,"tp2":108,"pullback_event_id":"same","pullback_episode_number":1}]
  a.append({**a[0],"day":"2025-01-01",
            "entry":{**a[0]["entry"],"ts":pit.dayts(start+dt.timedelta(days=1))+300000}})
  old=silo.simulate(a,start,start+dt.timedelta(days=1),intra=candle)
  new=silo.simulate(a,start,start+dt.timedelta(days=1),intra=candle,unique_event_on_execution=True)
  self.assertEqual(old["summary"]["closed_trades"],2) # P2 permits same event another day
  self.assertEqual(new["summary"]["closed_trades"],1) # P4b opt-in only
  self.assertNotIn("unique_pullback_events_actually_opened",old["summary"])

 def test_no_third_episode_can_open(self):
  d=dt.date(2025,1,1)
  c={"symbol":"ALTUSDT","day":"2024-12-31","rank":1,
     "admission_day":"2024-12-25","pullback_event_id":"e3","pullback_episode_number":3,
     "entry":{"ts":pit.dayts(d)+300000,"entry":100,"stop":98,"low":98/(1-.0075)},
     "tp1":104,"tp2":108}
  with self.assertRaisesRegex(RuntimeError,"THIRD_EPISODE_MUST_NOT_OPEN"):
   silo.simulate([c],d,d,intra=lambda s,d:([],{}),unique_event_on_execution=True)
if __name__=="__main__":unittest.main()
