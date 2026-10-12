#!/usr/bin/env python3
"""PIT symbol ranking: strict timestamp, delisted symbol, original top-10 no substitution."""
import datetime as dt, unittest
import historical_pit_universe_v1 as p
D=dt.date(2025,10,1)
START=D-dt.timedelta(days=90)
def series(amount=100,start=START,end=D,day_value=None):
 out={}
 d=start
 while d<=end:
  i=(d-start).days
  price=amount
  if d==D and day_value is not None:price=day_value
  out[p.dayts(d)]={"t":p.dayts(d),"o":price,"h":price*1.01,"l":price*.99,"c":price,"v":100.0}
  d+=dt.timedelta(days=1)
 return out
class RankingTests(unittest.TestCase):
 def test_historical_winner_not_current_fixed_coin_list(self):
  x={"BTCUSDT":series(500),"DELISTUSDT":series(100,day_value=190),"OTHERUSDT":series(100,day_value=110)}
  r=p.reconstruct(x,D)
  self.assertEqual(r["original_market_top10"][0]["symbol"],"DELISTUSDT")
  self.assertEqual(r["universe_observed_24h"],2)
 def test_new_listing_no_90days_stays_in_raw_rank_and_fails_leader_gate(self):
  x={"BTCUSDT":series(500),"NEWUSDT":series(100,start=D-dt.timedelta(days=1),day_value=400),
     "VETERANUSDT":series(100,day_value=125)}
  r=p.reconstruct(x,D)
  self.assertEqual(r["original_market_top10"][0]["symbol"],"NEWUSDT")
  self.assertFalse(r["original_market_top10"][0]["leader_gate"]["qualified_research_proxy"])
  self.assertIn("less_than_90",r["original_market_top10"][0]["leader_gate"]["reason"])
 def test_future_candle_does_not_change_past_ranking(self):
  x={"BTCUSDT":series(500),"AUSDT":series(100,day_value=120),"BUSDT":series(100,day_value=110)}
  before=p.reconstruct(x,D)
  dnext=D+dt.timedelta(days=1)
  x["BUSDT"][p.dayts(dnext)]={"t":p.dayts(dnext),"o":100,"h":2000,"l":100,"c":1990,"v":10000}
  after=p.reconstruct(x,D)
  self.assertEqual(before,after)
 def test_all_three_hard_gates_are_required(self):
  bx=series();btc=series(500)
  a=list(bx.values());b=list(btc.values())
  out=p.hard_gates(a,b)
  self.assertFalse(out["qualified_research_proxy"])
  self.assertFalse(out["hard2_first_wave_volume"])
  self.assertFalse(out["hard3_relative_strength"])
 def test_full_universe_rank_not_replaced_after_gate_failure(self):
  x={"BTCUSDT":series(500)}
  for i in range(13):
   s=f"COIN{i}USDT"
   x[s]=series(100,day_value=250-i)
  r=p.reconstruct(x,D)
  self.assertEqual(len(r["original_market_top10"]),10)
  self.assertEqual(r["original_market_top10"][0]["symbol"],"COIN0USDT")
  self.assertEqual(r["original_market_top10"][-1]["symbol"],"COIN9USDT")
  self.assertEqual(len(r["qualified_symbols"]),0)
if __name__=="__main__":unittest.main()
