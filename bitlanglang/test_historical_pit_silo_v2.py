#!/usr/bin/env python3
"""Original MD silo financing invariants under deterministic 5m market scenarios."""
import datetime as dt, unittest, math
import historical_pit_silo_v2 as p
import historical_pit_universe_v1 as pit

def tickday(day,default=100,tp1_index=None,tp2_index=None,stop_index=None,stop_price=97):
 records=[];marks={}
 for i in range(288):
  ts=pit.dayts(day)+i*300000
  price=default
  if tp1_index==i:price=104
  if tp2_index==i:price=108
  if stop_index==i:price=stop_price
  b={"t":ts,"o":price,"h":price+.05,"l":price-.10,"c":price,"v":1}
  records.append(b);marks[ts]=dict(b)
 return records,marks

def buy(day,symbol="SOLUSDT",price=100,stop=98):
 return {"symbol":symbol,"day":str(day-dt.timedelta(days=1)),"rank":1,
         "admission_day":str(day-dt.timedelta(days=5)),"pattern_types":["BUY2_PULLBACK"],
         "entry":{"ts":pit.dayts(day)+300000,"entry":price,"stop":stop,"low":stop/(1-.0075)},
         "tp1":104,"tp2":108}

class FixedSiloTests(unittest.TestCase):
 def test_profit_sweep_is_not_compounded_into_next_trade(self):
  d=dt.date(2025,1,1)
  def intra(s,day):
   return tickday(day,tp1_index=15,tp2_index=21)
  x=p.simulate([buy(d,"AUSDT"),buy(d+dt.timedelta(days=1),"BUSDT")],
               d,d+dt.timedelta(days=1),intra)
  self.assertEqual(len(x["trades"]),2)
  self.assertAlmostEqual(x["trades"][0]["sleeve_target"],1/3)
  self.assertAlmostEqual(x["trades"][1]["sleeve_target"],1/3)
  self.assertAlmostEqual(x["trades"][0]["notional"],x["trades"][1]["notional"])
  self.assertTrue(all(l["type"]=="PROFIT_SWEEP_TO_RESERVE" for l in x["wallet_transfers"]))
  self.assertAlmostEqual(x["summary"]["sleeve_after"],1/3)
  self.assertGreater(x["summary"]["external_reserve_after"],2/3)
  self.assertAlmostEqual(x["summary"]["final_total_wealth"],
                         x["summary"]["sleeve_after"]+x["summary"]["external_reserve_after"])
  self.assertTrue(all(abs(t["conservation_delta"])<1e-8 for t in x["trades"]))

 def test_loss_replenished_from_external_only(self):
  day=dt.date(2025,2,1)
  def intra(sym,d):return tickday(d,stop_index=10,stop_price=97)
  x=p.simulate([buy(day)],day,day,intra)
  self.assertEqual(x["summary"]["closed_trades"],1)
  self.assertEqual(x["wallet_transfers"][0]["type"],"LOSS_REPLENISH_FROM_RESERVE")
  self.assertAlmostEqual(x["summary"]["sleeve_after"],1/3)
  self.assertLess(x["summary"]["external_reserve_after"],2/3)
  self.assertLess(x["summary"]["return_pct"],0)
  self.assertAlmostEqual(x["summary"]["final_total_wealth"],
                         x["summary"]["external_reserve_after"]+x["summary"]["sleeve_after"])

 def test_dynamic_leverage_far_stop_and_cap(self):
  day=dt.date(2025,1,1)
  def intra(sym,d):return tickday(d,tp1_index=15,tp2_index=20)
  x=p.simulate([buy(day,stop=96)],day,day,intra)
  t=x["trades"][0]
  self.assertAlmostEqual(t["leverage"],2.5)
  self.assertAlmostEqual(t["notional"],(1/3)*2.5)
  self.assertAlmostEqual(t["leverage"]*t["stop_distance_pct_from_entry"],10.0)
  self.assertLessEqual(t["leverage"],5)

 def test_mark_gap_fails_closed(self):
  d=dt.date(2025,1,1)
  def intra(sym,day):
   if day==d:return tickday(day)
   raise RuntimeError("missing full mark-price day")
  with self.assertRaisesRegex(RuntimeError,"FAIL_CLOSED_FUTURES_MARK_MISSING"):
   p.simulate([buy(d)],d,d+dt.timedelta(days=1),intra)

 def test_no_twenty_day_forced_exit_or_end_sweep(self):
  day=dt.date(2025,3,1)
  def intra(sym,date):return tickday(date,default=101)
  x=p.simulate([buy(day)],day,day+dt.timedelta(days=22),intra)
  self.assertEqual(x["summary"]["closed_trades"],0)
  self.assertTrue(x["summary"]["has_open_position"])
  self.assertEqual(x["summary"]["transfer_events"],0)
  self.assertAlmostEqual(x["summary"]["sleeve_after"],1/3-((1/3)*5)*p.SIDE_COST)
  self.assertEqual(x["summary"]["total_days"],23)

 def test_doubling_milestone_not_minor_profit(self):
  day=dt.date(2025,4,1)
  def intra(sym,d):
   records,marks=tickday(d)
   # Synthetic exceptionally large profits deliberately, tests only tier logic:
   for i in (20,21):
    records[i]["h"]=400
    if i==20:
     records[i].update({"o":104,"c":104,"l":103.9})
     marks[records[i]["t"]]=dict(records[i])
    else:
     records[i].update({"o":400,"c":400,"l":399})
     marks[records[i]["t"]]=dict(records[i])
   return records,marks
  # A single 10x payout cannot happen with hardcoded TP2=108, so verify
  # a 2x tier is only reached after MANY fixed-ticket profitable exits.
  d1=dt.date(2025,4,1)
  opportunities=[buy(d1+dt.timedelta(days=i),symbol=f"ALT{i}USDT") for i in range(16)]
  def normal(sym,d):
   bars,marks=tickday(d,tp1_index=15,tp2_index=20)
   # After TP1, keep the tape above breakeven until TP2 so that the
   # fixed-capital tier milestone is actually crossed in the fixture.
   for i in range(16,20):
    bars[i].update({"o":104,"h":104.05,"l":103.9,"c":104})
    marks[bars[i]["t"]]=dict(bars[i])
   return bars,marks
  out=p.simulate(opportunities,d1,d1+dt.timedelta(days=15),normal)
  promoted=[t for t in out["wallet_transfers"] if t["type"]=="CAPITAL_TIER_DOUBLED"]
  self.assertEqual(len(promoted),1)
  self.assertEqual(out["summary"]["tier_at_end"],1)
  self.assertAlmostEqual(out["summary"]["fixed_sleeve_target_at_end"],2/3)
  self.assertGreaterEqual(out["summary"]["final_total_wealth"],2)
  self.assertLess(out["trades"][1]["total_wealth_before"],2)
  self.assertEqual(out["trades"][1]["sleeve_tier_at_entry"],0)
  self.assertAlmostEqual(out["trades"][1]["notional"],out["trades"][0]["notional"])
  self.assertTrue(all(abs(t["conservation_delta"])<1e-7 for t in out["trades"]))

if __name__=="__main__":unittest.main()
