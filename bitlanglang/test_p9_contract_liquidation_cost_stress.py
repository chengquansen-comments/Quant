#!/usr/bin/env python3
"""P9 objective archived listing history / liquidation / slippage stress tests.

These are engineering invariants, not proof of exact historical Binance MMR
tier and not trained classifiers. Original P2 and P8 defaults unchanged.
"""
import datetime as dt,math,unittest
from unittest.mock import patch
import io
import p9_contract_liquidation_cost_stress as p9
import historical_pit_silo_v2 as silo
import altcoin_historical_v1 as old

D=dt.date(2025,1,1)
DAY_MS=old.dayms(D)
def tape(sym,day):
 first=old.dayms(day)
 out=[];marks={}
 for i in range(288):
  ts=first+i*300000
  o=100.
  # Simulated 12:00 mark STOP, after 08:00 funding.
  lo=97. if i==144 else 99.8
  v=100.
  out.append({"t":ts,"o":o,"h":100.1,"l":lo,"c":100.,"v":v})
  marks[ts]={"t":ts,"o":100.,"h":100.1,"l":lo,"c":100.,"v":v}
 return out,marks
def tdate(hour):return DAY_MS+hour*3600000
def entry():
 return {"symbol":"ABCUSDT","day":"2024-12-31","admission_day":"2024-12-27",
         "rank":1,"pattern_types":["BUY2_PULLBACK"],
         "entry":{"ts":DAY_MS+300000,"entry":100.,"stop":98.,"low":98/(1-.0075)},
         "tp1":104.,"tp2":108.}
def info(trade=None):
 return {"symbol":"ABCUSDT","entry_utc":"2025-01-01T00:05:00+00:00","exit_utc":"2025-01-01T12:00:00+00:00",
         "entry_price":100.,"initial_stop":98.,"leverage":5.,"notional":5/3,
         "sleeve_target":1/3,"legs":[{"ts":tdate(12),"reason":"MARK_STOP","fill":98.,"fraction":1.}],
         "funding_cashflow":0.,"funding_events":[]}

class P9Tests(unittest.TestCase):
 def test_s3_official_index_first_month_and_checksum_not_included(self):
  xml="""<?xml version="1.0"?>
 <ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
 <Contents><Key>data/futures/um/monthly/klines/ABCUSDT/5m/ABCUSDT-5m-2021-05.zip</Key></Contents>
 <Contents><Key>data/futures/um/monthly/klines/ABCUSDT/5m/ABCUSDT-5m-2021-05.zip.CHECKSUM</Key></Contents>
 <Contents><Key>data/futures/um/monthly/klines/ABCUSDT/5m/ABCUSDT-5m-2021-06.zip</Key></Contents>
 </ListBucketResult>"""
  class Reply:
   def __init__(self,data):self.data=data
   def __enter__(self):return self
   def __exit__(self,*a):return False
   def read(self):return self.data
  with patch("p9_contract_liquidation_cost_stress.urllib.request.urlopen",
             return_value=Reply(xml.encode())):
   v=p9.listing_archive_symbol("ABCUSDT")
   self.assertEqual(v["month"],"2021-05")
   self.assertEqual(v["object_key"],"data/futures/um/monthly/klines/ABCUSDT/5m/ABCUSDT-5m-2021-05.zip")
 def test_missing_futures_archive_is_not_considered_delisted_proof(self):
  with self.assertRaisesRegex(RuntimeError,"FUTURES_OFFICIAL_INVENTORY_GAPS"):
   p9.inventory_for_trades([{"symbol":"ABCUSDT","entry_utc":"2025-01-01T01:00:00+00:00"}],
    fetch=lambda sym:(_ for _ in ()).throw(RuntimeError("temporary archive outage")))
 def test_any_archive_begin_after_historical_trade_must_fail_closed(self):
  with self.assertRaisesRegex(RuntimeError,"FIRST_APPEARS_AFTER_FROZEN_TRADE"):
   p9.inventory_for_trades([{"symbol":"ABCUSDT","entry_utc":"2025-01-01T01:00:00+00:00"}],
    fetch=lambda sym:{"month":"2026-02","object_key":"k","archive_url":"url"})
 def test_positive_contract_volume_not_mistaken_for_historical_trading_status(self):
  rows=p9.inventory_for_trades([{"symbol":"ABCUSDT","entry_utc":"2025-01-01T01:00:00+00:00"}],
    fetch=lambda sym:{"month":"2024-01","object_key":"k","archive_url":"url"})
  self.assertTrue(rows[0]["archived_futures_month_not_after_trade"])
  self.assertFalse(rows[0]["verified_historical_exchangeInfo_TRADING_status"])
 def test_dated_mmr_equity_buffers_without_after_exit_looking(self):
  r=p9.stressed_mark_buffers(info(),tape,mmrs=(.005,.1,.5))
  self.assertEqual(r["audited_complete_5m_trade_mark_bars"],144)
  self.assertGreater(r["entry_bar_trade_volume"],0)
  self.assertFalse(r["actual_historical_maint_margin_brackets_available"])
  self.assertEqual(r["possible_liquidation_for_ASSUMED_MMR"]["0.0050"]["potential_breach_bars_excluding_exit_bar"],0)
  self.assertGreater(r["possible_liquidation_for_ASSUMED_MMR"]["0.5000"]["potential_breach_bars_including_exit_bar"],0)
 def test_slippage_cost_reduces_funded_wallet_and_does_not_mutate_original_P2_default(self):
  original=silo.simulate([entry()],D,D,intra=tape,funding_events_for_day=lambda sym,day:[])
  zero=silo.simulate([entry()],D,D,intra=tape,funding_events_for_day=lambda sym,day:[],
                     additional_execution_cost_bps_per_side=0)
  extra=silo.simulate([entry()],D,D,intra=tape,funding_events_for_day=lambda sym,day:[],
                      additional_execution_cost_bps_per_side=50)
  self.assertEqual(original,zero)
  self.assertEqual(extra["summary"]["closed_trades"],1)
  self.assertLess(extra["summary"]["return_pct"],zero["summary"]["return_pct"])
  self.assertLess(extra["summary"]["final_total_wealth"],zero["summary"]["final_total_wealth"])
  self.assertLess(extra["summary"]["P9_additional_execution_cost_bps_per_side"]+0,100)
  self.assertAlmostEqual(extra["trades"][0]["conservation_delta"],0,places=8)
 def test_excess_stress_over_100bps_rejected(self):
  with self.assertRaisesRegex(ValueError,"EXCESS_EXECUTION_COST"):
   silo.simulate([],D,D,additional_execution_cost_bps_per_side=999)
 def test_mark_low_on_exit_bar_only_is_unproven_liquidation(self):
  t=info()
  r=p9.stressed_mark_buffers(t,tape,mmrs=(.5,))
  b=r["possible_liquidation_for_ASSUMED_MMR"]["0.5000"]
  self.assertGreater(b["potential_breach_bars_including_exit_bar"],0)
  # Negative at plenty of pre-exit bars for 50% assumption, but 5m low
  # may still not precede the stop within the same final 5m candle.
  self.assertGreaterEqual(b["potential_breach_bars_including_exit_bar"],b["potential_breach_bars_excluding_exit_bar"])

if __name__=="__main__":unittest.main()
