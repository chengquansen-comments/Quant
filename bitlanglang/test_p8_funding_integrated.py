#!/usr/bin/env python3
"""P8 exact funding debit/credit at historical 5m settlement with wallet tiers."""
import datetime as dt,unittest
import historical_pit_silo_v2 as silo
import p8_funding_integrated_backtest as p8
import p7_funding_contract_audit as p7
import altcoin_historical_v1 as old

D=dt.date(2025,1,1)
DAYMS=old.dayms(D)
def mk(day, tp1_at=0, stop_at=0):
 start=old.dayms(day);xs=[];marks={}
 for i in range(288):
  k=start+i*300000
  high=105 if (tp1_at and i==tp1_at) else 100.7
  low=97 if (stop_at and i==stop_at) else 100.2
  mark={"t":k,"o":100.5,"h":100.8,"l":low,"c":100.5,"v":100}
  bar={"t":k,"o":100.5,"h":high,"l":100.2,"c":100.5,"v":100}
  xs.append(bar);marks[k]=mark
 return xs,marks
def candidate(day,rank=1):
 return {"symbol":"AAAUSDT","day":str(day-dt.timedelta(days=1)),"rank":rank,
         "admission_day":"2024-12-20","pattern_types":["BUY2_PULLBACK"],
         "entry":{"ts":old.dayms(day)+300000,"entry":100,"stop":98,"low":98/(1-.0075)},
         "tp1":104,"tp2":108}
def hrs(h):return DAYMS+h*3600000
class FundingIntegrated(unittest.TestCase):
 def test_actual_fee_debit_changes_closed_wallet_and_cash_conservation(self):
  c=candidate(D)
  def tape(sym,day):return mk(day,stop_at=110)
  def funding(sym,day):
   return [{"t":old.dayms(day)+8*3600000+6,"rate":.001}]
  base=silo.simulate([c],D,D,intra=tape)
  paid=silo.simulate([c],D,D,intra=tape,funding_events_for_day=funding)
  self.assertEqual(base["summary"]["closed_trades"],1)
  self.assertEqual(paid["summary"]["closed_trades"],1)
  self.assertNotIn("official_funding_cashflow",base["summary"])
  self.assertEqual(paid["summary"]["official_funding_settlement_events"],1)
  exact=-paid["trades"][0]["notional"]*(100.5/100)*.001
  self.assertAlmostEqual(paid["summary"]["official_funding_cashflow"],exact,places=9)
  self.assertAlmostEqual(paid["trades"][0]["trade_net_pnl"]-base["trades"][0]["trade_net_pnl"],exact,places=9)
  self.assertAlmostEqual(paid["summary"]["final_total_wealth"]-base["summary"]["final_total_wealth"],exact,places=9)
  self.assertAlmostEqual(paid["trades"][0]["conservation_delta"],0.,places=9)
  self.assertEqual(paid["trades"][0]["funding_settlements"],1)
 def test_negative_funding_paid_to_long_increases_net_wallet(self):
  c=candidate(D)
  def provider(sym,d):return [{"t":old.dayms(d)+8*3600000,"rate":-.003}]
  z=silo.simulate([c],D,D,intra=lambda s,d:mk(d,stop_at=110),
                  funding_events_for_day=provider)
  self.assertGreater(z["summary"]["official_funding_cashflow"],0)
  self.assertAlmostEqual(z["summary"]["final_total_wealth"]-1,z["trades"][0]["trade_net_pnl"],places=9)
 def test_partial_first_take_profit_reduces_funding_quantity(self):
  # TP1 at 06:00, stop moved to breakeven; no stop until 09:10.
  c=candidate(D)
  def tape(sym,day):return mk(day,tp1_at=72,stop_at=111)
  def provider(sym,day):return [{"t":old.dayms(day)+8*3600000+5,"rate":.001}]
  z=silo.simulate([c],D,D,intra=tape,funding_events_for_day=provider)
  self.assertEqual(z["trades"][0]["funding_settlements"],1)
  self.assertEqual(z["trades"][0]["funding_events"][0]["remaining"],.5)
  expect=-z["trades"][0]["notional"]*.5*(100.5/100)*.001
  self.assertAlmostEqual(z["summary"]["official_funding_cashflow"],expect,places=9)
  self.assertEqual(z["trades"][0]["legs"][0]["reason"],"TP1_HALF")
 def test_missing_historical_funding_month_fails_closed(self):
  provider=p8.funding_provider({})
  c=candidate(D)
  with self.assertRaisesRegex(RuntimeError,"UNVERIFIED_FUNDING_SYMBOL_MONTH"):
   silo.simulate([c],D,D,intra=lambda s,d:mk(d,stop_at=110),
                 funding_events_for_day=provider)
 def test_frozen_samebar_stop_missing_funding_archive_exempt_only_when_proven(self):
  provider=p8.funding_provider({},instant_flat_exemptions={("AAAUSDT",D)})
  self.assertEqual(provider("AAAUSDT",D),[])
  with self.assertRaisesRegex(RuntimeError,"UNVERIFIED_FUNDING_SYMBOL_MONTH"):
   provider("AAAUSDT",D+dt.timedelta(days=1))
  with self.assertRaisesRegex(RuntimeError,"UNVERIFIED_FUNDING_SYMBOL_MONTH"):
   provider("SOMEOTHERUSDT",D)

 def test_same_candle_immediate_exit_cannot_accrue_funding_outside_open(self):
  c=candidate(D)
  def tape(sym,day):return mk(day,stop_at=1)
  def provider(sym,day):return [{"t":old.dayms(day)+8*3600000,"rate":.001}]
  z=silo.simulate([c],D,D,intra=tape,funding_events_for_day=provider)
  self.assertEqual(z["summary"]["official_funding_settlement_events"],0)
  self.assertEqual(z["summary"]["closed_trades"],1)
 def test_funding_on_same_bar_as_stop_charged_conservatively(self):
  c=candidate(D)
  def provider(sym,day):return [{"t":old.dayms(day)+8*3600000+6,"rate":.002}]
  z=silo.simulate([c],D,D,intra=lambda s,d:mk(d,stop_at=96),
                  funding_events_for_day=provider)
  self.assertEqual(z["summary"]["funding_same_bar_intrabar_exit_order_uncertain"],1)
  self.assertLess(z["summary"]["official_funding_cashflow"],0)
 def test_historic_funding_archive_provider_strict_and_day_fence(self):
  r={("AAAUSDT",2025,1):[
   {"symbol":"AAAUSDT","t":old.dayms(D),"rate":.001},
   {"symbol":"AAAUSDT","t":old.dayms(D+dt.timedelta(days=1)),"rate":.002}]}
  f=p8.funding_provider(r)
  self.assertEqual(len(f("AAAUSDT",D)),1)
  self.assertEqual(len(f("AAAUSDT",D+dt.timedelta(days=1))),1)
  self.assertEqual(f("AAAUSDT",D)[0]["rate"],.001)
  with self.assertRaisesRegex(RuntimeError,"UNVERIFIED_FUNDING_SYMBOL_MONTH"):
   f("OTHERUSDT",D)
 def test_frozen_trade_pairing_respects_exact_identity(self):
  x=[{"symbol":"AA","entry_utc":"2025-01-01","exit_utc":"2025-01-02"}]
  self.assertTrue(p8.same_fills(x,x)["exact_same_fills"])
  self.assertFalse(p8.same_fills([],x)["exact_same_fills"])
if __name__=="__main__":unittest.main()
