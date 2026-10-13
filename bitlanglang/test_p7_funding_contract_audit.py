#!/usr/bin/env python3
"""P7 local deterministic funds/contract shadow safety unit tests."""
import csv,datetime as dt,io,math,tempfile,unittest,zipfile
import p7_funding_contract_audit as p

def t(s):
 return int(dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()*1000)
def make_zip(csv_data,name="ABCUSDT-fundingRate-2025-01.csv"):
 mem=io.BytesIO()
 with zipfile.ZipFile(mem,"w",compression=zipfile.ZIP_DEFLATED) as z:z.writestr(name,csv_data)
 return mem.getvalue()
def trade():
 return {"symbol":"ABCUSDT","entry_utc":"2025-01-01T01:00:00+00:00",
         "exit_utc":"2025-01-02T01:00:00+00:00",
         "entry_price":100.,"initial_stop":98.,"notional":2.,
         "sleeve_target":.333333333333,
         "legs":[{"ts":t("2025-01-01T12:00:00Z"),"reason":"TP1_HALF","fraction":.5,"fill":104.},
                 {"ts":t("2025-01-02T00:00:00Z"),"reason":"TP2_EXIT","fraction":.5,"fill":108.}]}

class FundingTests(unittest.TestCase):
 def test_parse_official_funding_archive_schema_and_ms_timestamps(self):
  raw=make_zip("calc_time,funding_interval_hours,last_funding_rate\n"
                +f"{t('2025-01-01T08:00:00Z')},8,0.0001\n"
                +f"{t('2025-01-01T16:00:00Z')},8,-0.0002\n")
  rows=p.parse_funding_zip(raw,"ABCUSDT",(2025,1))
  self.assertEqual(len(rows),2)
  self.assertAlmostEqual(rows[0]["rate"],0.0001)
  self.assertEqual(rows[0]["t"],t("2025-01-01T08:00:00Z"))
 def test_conflicting_duplicates_and_schema_fail_closed(self):
  now=t("2025-01-01T08:00:00Z")
  raw=make_zip(f"calc_time,last_funding_rate\n{now},0.001\n{now},0.003\n")
  with self.assertRaisesRegex(RuntimeError,"DUPLICATE_CONFLICTING"):
   p.parse_funding_zip(raw,"ABCUSDT",(2025,1))
  raw=make_zip(f"timestamp,value\n{now},0.001\n")
  with self.assertRaisesRegex(RuntimeError,"UNKNOWN_OFFICIAL_FUNDING_SCHEMA"):
   p.parse_funding_zip(raw,"ABCUSDT",(2025,1))
 def test_real_frozen_same_bar_stop_is_valid_and_has_no_funding_settlement(self):
  # P2 has a true NKNUSDT entry and stop sharing one 5m open timestamp.
  u=trade()
  u["exit_utc"]=u["entry_utc"]
  u["legs"]=[{"ts":t("2025-01-01T01:00:00Z"),"fraction":1.,"reason":"MARK_STOP","fill":98.}]
  self.assertEqual(p.trade_funding_windows([u]),[])
  self.assertEqual(p.settlements_in_trade(u,{}),[])
  rows,cash=p.funding_for_trade(u,[],lambda s,ts:100.)
  self.assertEqual(rows,[])
  self.assertEqual(cash,0.)
  def tape(sym,date):
   stamp=t("2025-01-01T00:00:00Z")
   xs=[];marks={}
   for i in range(288):
    k=stamp+i*300000
    x={"t":k,"o":100.,"h":100.1,"l":99.,"c":100.,"v":10.}
    xs.append(x);marks[k]=x
   return xs,marks
  risk=p.market_access_tape_and_buffer(u,intraday=tape)
  self.assertEqual(risk["five_min_bars_with_open_position"],1)

 def test_no_funding_month_is_not_zero(self):
  with self.assertRaisesRegex(RuntimeError,"MISSING_FUNDING_ARCHIVE"):
   p.settlements_in_trade(trade(),{})
 def test_long_position_pays_positive_and_receives_negative(self):
  u=trade()
  events=[{"t":t("2025-01-01T08:00:00Z"),"rate":.001,"archive_month":"2025-01"},
          {"t":t("2025-01-01T16:00:00Z"),"rate":-.002,"archive_month":"2025-01"}]
  rows,cash=p.funding_for_trade(u,events,lambda s,ts:100.)
  self.assertEqual(len(rows),2)
  self.assertAlmostEqual(rows[0]["cashflow_starting_wealth"],-0.002)
  self.assertAlmostEqual(rows[1]["cashflow_starting_wealth"],0.002)
  self.assertAlmostEqual(cash,0)
  self.assertEqual([e["open_fraction_before_bar"] for e in rows],[1.,.5])
 def test_trade_same_bar_funding_is_flagged_not_silently_precise(self):
  u=trade()
  e={"t":t("2025-01-01T12:00:00Z"),"rate":.001,"archive_month":"2025-01"}
  rows,_=p.funding_for_trade(u,[e],lambda s,ts:100.)
  self.assertTrue(rows[0]["same_bar_exit_order_ambiguous"])
  self.assertEqual(rows[0]["open_fraction_before_bar"],1.0)
 def test_funding_before_entry_or_after_exit_fails_closed(self):
  u=trade()
  for when in (t("2025-01-01T00:00:00Z"),t("2025-01-02T03:00:00Z")):
   with self.assertRaisesRegex(RuntimeError,"OUTSIDE_OPEN_POSITION"):
    p.funding_for_trade(u,[{"t":when,"rate":.001,"archive_month":"2025-01"}],
                        lambda s,ts:100.)
 def test_real_event_requires_month_source_and_exact_open_interval(self):
  u=trade()
  ts=t("2025-01-01T08:00:00Z")
  e=[{"t":ts,"rate":.001,"archive_month":"2025-01"}]
  records={("ABCUSDT",2025,1):e}
  self.assertEqual(p.settlements_in_trade(u,records),e)
 def test_no_funding_long_hold_must_fail_even_if_archive_exists(self):
  u=trade()
  records={("ABCUSDT",2025,1):[{"t":t("2025-01-01T00:00:00Z"),
                                  "rate":.001,"archive_month":"2025-01"}]}
  with self.assertRaisesRegex(RuntimeError,"DAYLONG_POSITION_WITH_NO_FUNDING"):
   p.settlements_in_trade(u,records)
 def test_zero_volume_is_futures_eligibility_warning_not_proof_of_delisting(self):
  # Complete 288x 5m historical trade and mark bars on open and exit dates.
  u=trade()
  u["exit_utc"]="2025-01-01T01:10:00+00:00"
  u["legs"]=[{"ts":t("2025-01-01T01:10:00Z"),"reason":"MARK_STOP","fraction":1.,"fill":98.}]
  start=dt.date(2025,1,1)
  def tape(sym,day):
   stamp=int(dt.datetime.combine(day,dt.time(),dt.timezone.utc).timestamp()*1000)
   xs=[];marks={}
   for i in range(288):
    ts=stamp+i*300000
    b={"t":ts,"o":100.,"h":101.,"l":99.,"c":100.,"v":0 if i==12 else 100}
    xs.append(b);marks[ts]=dict(b)
   return xs,marks
  r=p.market_access_tape_and_buffer(u,intraday=tape)
  self.assertEqual(r["five_min_bars_with_open_position"],3)
  self.assertEqual(r["zero_volume_bars"],1)
  self.assertFalse(r["exact_historical_contract_trading_status_verified"])
  self.assertEqual(r["potential_margin_breaches"]["0.005"],0)

if __name__=="__main__":unittest.main()
