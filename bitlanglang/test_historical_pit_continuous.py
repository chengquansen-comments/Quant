#!/usr/bin/env python3
"""Deterministic P1 continuous portfolio checks; no exchange required."""
import datetime as dt,unittest
from unittest.mock import patch
import historical_pit_continuous_v1 as p
import historical_pit_universe_v1 as pit
def candles(day,at=100,first=None,second=None):
 ts=pit.dayts(day);bars=[];marks={}
 for i in range(288):
  t=ts+i*300000
  px=at
  if first is not None and i==first:px=104
  if second is not None and i==second:px=108
  h=px+(.01 if first is not None and i in (first,second) else .02)
  l=px-.1
  b={"t":t,"o":px,"h":h,"l":l,"c":px,"v":100}
  bars.append(b);marks[t]=dict(b)
 return bars,marks
def entry(symbol,day,at=100,signal=None):
 return {"symbol":symbol,"rank":1,"day":str(signal or (day-dt.timedelta(days=1))),
         "admission_day":"2025-01-01","pattern_types":["BUY2_PULLBACK"],
         "entry":{"ts":pit.dayts(day)+300000,"entry":at,"stop":98,"low":99},
         "tp1":104,"tp2":108}
class ContinuityTests(unittest.TestCase):
 def test_two_months_one_cash_account_and_busy_block(self):
  jan=dt.date(2025,1,31);feb=dt.date(2025,2,1)
  b1=candles(jan);b2=candles(feb,first=40,second=43)
  def fake(symbol,day):
   if day==jan:return b1
   if day==feb:return b2
   raise RuntimeError("missing")
  r=p.portfolio_run([entry("AUSDT",jan),entry("BUSDT",feb)],jan,feb,fake)
  self.assertEqual(r["stats"]["calendar_days"],2)
  self.assertEqual(r["stats"]["completed_trades"],1)
  self.assertEqual(r["stats"]["rejected_candidates"]["existing_position_blocks_entry"],1)
  self.assertEqual(len(r["daily_nav"]),2)
  self.assertGreater(r["daily_nav"][-1]["nav"],r["daily_nav"][0]["nav"])
  self.assertGreater(r["stats"]["intraday_mark_observations"],288)
  self.assertIsNone(r["open_position"])
 def test_hold_more_than_20_days_without_forced_exit(self):
  start=dt.date(2025,3,1);end=start+dt.timedelta(days=22)
  def fake(sym,day):return candles(day,at=101)
  r=p.portfolio_run([entry("SLOWUSDT",start)],start,end,fake)
  self.assertEqual(r["stats"]["completed_trades"],0)
  self.assertTrue(r["stats"]["open_at_study_end"])
  self.assertEqual(r["stats"]["calendar_days"],23)
  self.assertIsNotNone(r["open_position"])
  self.assertGreater(r["stats"]["intraday_mark_observations"],23*280)
 def test_missing_futures_marks_after_entry_invalidates_backtest(self):
  start=dt.date(2025,1,31);end=dt.date(2025,2,1)
  def fake(sym,day):
   if day==start:return candles(day)
   raise RuntimeError("historical missing")
  with self.assertRaisesRegex(RuntimeError,"FAIL_CLOSED_OPEN_POSITION_MARK_DATA"):
   p.portfolio_run([entry("AUSDT",start)],start,end,fake)
 def test_study_dates_must_have_every_day(self):
  jan=dt.date(2025,1,1)
  base={"original_market_top10":[{"symbol":str(x)} for x in range(10)],"watchlist":[]}
  x={"study_dates":["2025-01-01","2025-01-03"],
     "warmup_snapshots":[{}]*30,
     "snapshots":[dict(base,as_of_utc=(jan+dt.timedelta(days=i+1)).isoformat()) for i in (0,2)]}
  with self.assertRaisesRegex(ValueError,"NONCONTIGUOUS"):p.schedule(x)
if __name__=="__main__":unittest.main()
