#!/usr/bin/env python3
"""C deterministic tests: parity with frozen P2, no retrospective fills,
five-minute idempotence, live funding, isolated one-third capital and restarts.
Zero Binance account access and zero real orders, all injected synthetic data.
"""
from __future__ import annotations
import copy,datetime as dt,json,pathlib,tempfile,types,unittest
from unittest import mock
import paper_shared as shared
import paper_engine as eng
import paper_market as feed
import paper_runner as runner
import historical_pit_universe_v1 as pit
import historical_pit_trade_v1 as frozen
import altcoin_historical_v1 as setups

DAY=dt.date(2025,1,1)
D=pit.dayts(DAY)
F=shared.FIVE_MS

def tbar(k,o=100.,hi=101.,lo=99.,cl=100.,vol=10.):
 return {"t":k,"o":o,"h":hi,"l":lo,"c":cl,"v":vol}
def fake_watch():
 s=eng.fresh_state(9000.,D+shared.DAY_MS)
 s["latest_daily_day"]="2025-01-01"
 s["watchlist"]={"AAAUSDT":{"symbol":"AAAUSDT","admission_day":"2024-12-29"}}
 s["signals"]={"AAAUSDT":{"symbol":"AAAUSDT","day":"2025-01-01",
  "rank":1,"admission_day":"2024-12-29","pattern_types":["BUY2_PULLBACK"],
  "history":[tbar(D-i*shared.DAY_MS) for i in range(89,-1,-1)]}}
 return s
def plan(ts):
 return {"symbol":"AAAUSDT","entry":{"ts":ts,"entry":100.,"mark":100.,"low":98./(1-.0075),"stop":98.},
         "tp1":105.,"tp2":110.,"rank":1,"day":"2025-01-01",
         "admission_day":"2024-12-29","pattern_types":["BUY2_PULLBACK"]}

class FrozenP2ParityTests(unittest.TestCase):
 def test_reconstruct_and_watchlist_exact_same_frozen_functions(self):
  one=dt.date(2025,2,1)
  start=pit.dayts(one)
  btc={}
  assets={}
  for i in range(90):
   ts=start-(89-i)*shared.DAY_MS
   btc[ts]=tbar(ts,o=100+i/3,hi=101+i/3,lo=99+i/3,cl=100+i/3,vol=100)
  assets["BTCUSDT"]=btc
  for j in range(13):
   sm="ALT"+str(j)+"USDT"
   assets[sm]={}
   for i in range(90):
    ts=start-(89-i)*shared.DAY_MS
    v=10+j/2 + i*(.05+.001*j)
    assets[sm][ts]=tbar(ts,o=v,hi=v*1.02,lo=v*.98,
                         cl=v,vol=100+2*i)
  # Direct P2 functions and paper wrapper produce byte-identical selection.
  control=pit.reconstruct(assets,one)
  pool=pit.evolve_watchlist(assets,control,one,{})
  got,watch=shared.rebuild_leader_day(one,assets,{})
  self.assertEqual(got,control)
  self.assertEqual(watch,pool)
  self.assertEqual(len(got["original_market_top10"]),10)
  self.assertEqual(len(set(x["symbol"] for x in got["original_market_top10"])),10)
 def test_paper_buy2_is_same_frozen_three_setups_and_same_watchlist_date(self):
  snap={"as_of_utc":"2025-01-02T00:00:00+00:00",
        "watchlist":[{"symbol":"AAAUSDT","admission_day":"2024-12-29",
                      "rank_at_admission":1,
                      "market_temperature_pass_on_day":True,
                      "admission_as_of_utc":"2024-12-30T00:00:00+00:00"}],
        "original_market_top10":[]}
  seq={tbar(D-i*shared.DAY_MS)["t"]:tbar(D-i*shared.DAY_MS) for i in range(89,-1,-1)}
  with mock.patch.object(setups,"three_setups",return_value=[("BUY2_PULLBACK",8,110,80)]) as f:
   paper=shared.daily_buy_candidates(snap,{"AAAUSDT":seq})
   a=frozen.pit.last_k(seq,DAY,90)
   orig=setups.three_setups(a,89)
  self.assertEqual(paper["AAAUSDT"]["pattern_types"],[orig[0][0]])
  self.assertEqual(paper["AAAUSDT"]["history"],a)
  self.assertGreaterEqual(f.call_count,2)
 def test_first_valid_nextbar_same_P2_and_never_fill_missed(self):
  current=D+7*F
  xs=[tbar(D+i*F,o=100,hi=100.3,lo=99.8,cl=100,vol=2) for i in range(8)]
  xs[0]["l"]=98.9;xs[1]["l"]=99
  xs[2]["l"]=98.1
  xs[3]["l"]=98.7;xs[4]["l"]=98.7;xs[5]["l"]=98.8
  xs[6].update({"o":99.5,"h":101.2,"l":99.2,"c":101.1})
  xs[7].update({"o":101.3,"c":101.3,"h":101.3,"l":101.3})
  marks={x["t"]:dict(x) for x in xs}
  s=fake_watch()["signals"]["AAAUSDT"]
  old=setups.find_turn(xs,marks)
  self.assertEqual(old["ts"],current)
  with mock.patch.object(setups,"targets",return_value=(105.,110.,4.,8.)):
   found,why=shared.confirm_next_open(s,xs,marks,current+12000)
   self.assertIsNone(why)
   self.assertEqual(found["entry"],old)
   late,why=shared.confirm_next_open(s,xs,marks,current+120000)
   self.assertIsNone(late)
   self.assertEqual(why,"paper_execution_window_passed")
   nxt=tbar(current+F,100.5,101,100,100.5,1)
   missed,why=shared.confirm_next_open(s,xs+[nxt],{**marks,nxt["t"]:nxt},
                                         current+F+11000)
   self.assertIsNone(missed)
   self.assertEqual(why,"first_5m_turn_already_missed_no_retrofill")

class AccountTests(unittest.TestCase):
 def test_no_real_orders_and_fixed_sleeve(self):
  s=fake_watch();ts=D+shared.DAY_MS
  self.assertTrue(eng.open_paper(s,plan(ts),ts))
  self.assertEqual(s["mode"],"PAPER_NO_ORDERS")
  self.assertIsNotNone(s["position"])
  self.assertAlmostEqual(s["position"]["leverage"],5.,places=10)
  self.assertAlmostEqual(s["wallet"]["reserve"],6000)
  self.assertAlmostEqual(s["wallet"]["sleeve"],3000-3000*5*.001)
  with self.assertRaisesRegex(RuntimeError,"SINGLE_POSITION"):
   eng.open_paper(s,plan(ts),ts)
  self.assertTrue(eng.verify_full_journal(s))
 def test_official_funding_and_tp1_then_tp2_book_once_and_sweep_profit(self):
  s=fake_watch();t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  b1=tbar(t,100,106,100.3,105.5)
  mk1=tbar(t,100,106,100.2,105.2)
  r=eng.process_closed_bars(s,[b1],{t:mk1},[{"t":t+1000,"rate":.0001}])
  self.assertEqual(r,1)
  p=s["position"]
  self.assertIsNotNone(p)
  self.assertEqual(p["remaining"],.5)
  self.assertEqual(p["stop"],100)
  self.assertGreater(p["funding_seen_ms"][0],t)
  self.assertLess(p["funding_cashflow"],0)
  n=len(s["journal"])
  eng.process_closed_bars(s,[b1],{t:mk1},[{"t":t+1000,"rate":.0001}])
  self.assertEqual(len(s["journal"]),n)
  b2=tbar(t+F,100,111,100.2,110.1)
  mk2=tbar(t+F,100,110.5,100.1,108)
  eng.process_closed_bars(s,[b2],{t+F:mk2},[{"t":t+1000,"rate":.0001}])
  self.assertIsNone(s["position"])
  self.assertEqual(len(s["closed_trades"]),1)
  z=s["closed_trades"][0]
  self.assertEqual([x["reason"] for x in z["legs"]],["TP1_HALF","TP2_EXIT"])
  self.assertEqual(z["funding_seen_ms"] if "funding_seen_ms" in z else [],[])
  self.assertAlmostEqual(z["conservation_delta"],0,places=8)
  self.assertAlmostEqual(s["wallet"]["sleeve"],3000,places=7)
  self.assertGreater(s["wallet"]["reserve"],6000)
  self.assertTrue(eng.verify_full_journal(s))
 def test_mark_stop_precedes_synthetic_profitable_tp_same_candle(self):
  s=fake_watch();t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  x=tbar(t,100,120,95,97.5)
  eng.process_closed_bars(s,[x],{t:x},[])
  self.assertEqual([k["reason"] for k in s["closed_trades"][0]["legs"]],["MARK_STOP"])
  self.assertEqual(len(s["closed_trades"]),1)
  self.assertLess(s["closed_trades"][0]["trade_net_pnl"],0)
 def test_replay_after_restart_is_idempotent(self):
  s=fake_watch();t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  b=tbar(t,100,101,100.2,100.5)
  eng.process_closed_bars(s,[b],{t:b},[])
  serialized=json.loads(json.dumps(s))
  eng.require_state(serialized)
  self.assertTrue(eng.verify_full_journal(serialized))
  count=len(serialized["journal"])
  eng.process_closed_bars(serialized,[b],{t:b},[])
  self.assertEqual(len(serialized["journal"]),count)
  self.assertEqual(serialized["position"]["last_processed_bar_ts"],t)
 def test_missing_futures_mark_gap_never_auto_fills(self):
  s=fake_watch();t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  with self.assertRaisesRegex(RuntimeError,"MISSING_HISTORICAL_FUTURES_CANDLE"):
   eng.process_closed_bars(s,[tbar(t+F)],{t+F:tbar(t+F)},[])
  with self.assertRaisesRegex(RuntimeError,"FUTURES_MARK_KLINE_MISSING"):
   eng.process_closed_bars(s,[tbar(t)],{},[])
  self.assertEqual(s["position"]["last_processed_bar_ts"],t-F)
 def test_settle_reserve_exhaustion_kill(self):
  s=fake_watch();s["wallet"]["reserve"]=1
  t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  b=tbar(t,100,101,50,55)
  eng.process_closed_bars(s,[b],{t:b},[])
  self.assertEqual(s["status"],"HALTED")
  self.assertEqual(s["last_error"],"RESERVE_EXHAUSTED_REQUIRE_MANUAL_REVIEW")
 def test_hash_tamper_detected(self):
  s=fake_watch();t=D+shared.DAY_MS;eng.open_paper(s,plan(t),t)
  s["journal"][0]["payload"]["entry"]=999
  with self.assertRaisesRegex(RuntimeError,"JOURNAL_MUTATED"):
   eng.verify_full_journal(s)
 def test_daily_duplicate_idempotent_and_gap_refused(self):
  s=eng.fresh_state(3000)
  t=D+shared.DAY_MS+12000
  snap={"as_of_utc":"2025-01-02T00:00:00+00:00",
        "original_market_top10":[{"symbol":f"SYM{i}USDT"} for i in range(10)],
        "watchlist":[],"watchlist_removals":[]}
  self.assertTrue(eng.set_daily_snapshot(s,snap,{}, {},{},t))
  old=len(s["journal"])
  self.assertFalse(eng.set_daily_snapshot(s,snap,{}, {},{},t))
  self.assertEqual(len(s["journal"]),old)
  t2=t+2*shared.DAY_MS
  future={**snap,"as_of_utc":"2025-01-04T00:00:00+00:00"}
  with self.assertRaisesRegex(RuntimeError,"MISSED_DAILY"):
   eng.set_daily_snapshot(s,future,{}, {},{},t2)

class MultiTickEndToEndTests(unittest.TestCase):
 def test_full_daily_admission_live_first_5m_then_funding_half_tp2_and_restart(self):
  """No Binance account API: external public candles drive complete C wallet."""
  midnight=D+shared.DAY_MS
  entry_t=midnight+7*F
  xs=[tbar(midnight+i*F,100,100.3,99.8,100,3) for i in range(8)]
  xs[0]["l"]=98.9;xs[1]["l"]=99
  xs[2]["l"]=98.1
  xs[3]["l"]=98.7;xs[4]["l"]=98.7;xs[5]["l"]=98.8
  xs[6].update({"o":99.5,"h":101.2,"l":99.2,"c":101.1})
  xs[7].update({"o":101.3,"c":101.3,"h":101.3,"l":101.3})
  marks={x["t"]:dict(x) for x in xs}
  s=eng.fresh_state(9000.)
  signal=fake_watch()["signals"]["AAAUSDT"]
  snapshot={"as_of_utc":"2025-01-02T00:00:00+00:00",
            "original_market_top10":[{"symbol":f"SYM{i}USDT"} for i in range(10)],
            "watchlist":[{"symbol":"AAAUSDT","admission_day":"2024-12-29",
                          "rank_at_admission":1,"market_temperature_pass_on_day":True}],
            "watchlist_removals":[]}
  class Public:
   now=entry_t+10000
   def server_ms(self):return self.now
   def ranked_daily_snapshot(self,day,pool):
    self_ref_day=str(day)
    if self_ref_day!="2025-01-01":raise RuntimeError("BAD_STALE_DAILY_CUTOFF")
    return snapshot,{"AAAUSDT":{"symbol":"AAAUSDT",
                       "admission_day":"2024-12-29"}},{"AAAUSDT":signal},{"ranked_all_spot":True}
   def active_usdm_symbols(self):return {"AAAUSDT"}
   def candidate_5m_day(self,symbol,now):return xs,marks
   def closed_position_bars(self,symbol,after,now):
    end=now//F*F-F
    valid=[b for b in self.recovery if after<b["t"]<=end]
    return valid,{b["t"]:self.rmarks[b["t"]] for b in valid}
   def settled_funding(self,symbol,after,now):
    return [{"t":entry_t+1000,"rate":.0001}]
  m=Public()
  price=xs[7]["o"]
  m.recovery=[
   tbar(entry_t,price,106,102,105.6),
   tbar(entry_t+F,price,111,102,110.2)]
  m.rmarks={z["t"]:tbar(z["t"],price,z["h"],102,z["c"]) for z in m.recovery}
  with mock.patch.object(setups,"targets",return_value=(105.,110.,4.,8.)):
   x=eng.on_poll(s,m)
   self.assertEqual(x["status"],"PAPER_OPENED")
   self.assertEqual(s["latest_daily_day"],"2025-01-01")
   self.assertEqual(s["position"]["entry_ts"],entry_t)
   self.assertEqual(len(s["closed_trades"]),0)
   m.now=entry_t+F+10000
   eng.on_poll(s,m)
   self.assertEqual(s["position"]["remaining"],.5)
   self.assertEqual(len(s["position"]["funding_seen_ms"]),1)
   m.now=entry_t+2*F+10000
   eng.on_poll(s,m)
   self.assertEqual(len(s["closed_trades"]),1)
   self.assertIsNone(s["position"])
   final=s["closed_trades"][0]
   self.assertEqual([z["reason"] for z in final["legs"]],["TP1_HALF","TP2_EXIT"])
   self.assertAlmostEqual(final["conservation_delta"],0,places=8)
   self.assertAlmostEqual(s["wallet"]["sleeve"],3000,places=8)
   self.assertGreater(s["wallet"]["reserve"],6000)
   self.assertTrue(eng.verify_full_journal(s))
   # A duplicate run at the SAME time cannot refill a past 5m opening.
   recovered=json.loads(json.dumps(s))
   eng.on_poll(recovered,m)
   self.assertEqual(len(recovered["closed_trades"]),1)
   self.assertEqual(recovered["wallet"],s["wallet"])
   eng.verify_full_journal(recovered)

class LiveOperationalSafetyTests(unittest.TestCase):
 def test_http451_public_exchange_unavailable_while_flat_no_trades_no_permanent_account_halt(self):
  s=eng.fresh_state(10000.)
  class Blocked:
   def server_ms(self):raise RuntimeError("HTTP451 geographic access denied")
  r=eng.on_poll(s,Blocked())
  self.assertEqual(r["status"],"DATA_UNAVAILABLE_NO_TRADE")
  self.assertEqual(s["status"],"ACTIVE")
  self.assertIsNone(s["position"])
  self.assertIn("HTTP451",s["last_error"])
  self.assertTrue(any(e["kind"]=="PUBLIC_MARKET_OUTAGE_FLAT_NO_ORDER" for e in s["journal"]))
  eng.verify_full_journal(s)
 def test_public_source_unavailable_with_open_position_permanently_blocks_unsafe_guesswork(self):
  s=fake_watch()
  t=D+shared.DAY_MS
  eng.open_paper(s,plan(t),t)
  class Blocked:
   def server_ms(self):raise RuntimeError("Binance futures 451")
  r=eng.on_poll(s,Blocked())
  self.assertEqual(r["status"],"HALTED")
  self.assertIsNotNone(s["position"])
  self.assertIn("POSITION_MARK_SERVER_UNAVAILABLE",s["last_error"])
  with self.assertRaisesRegex(RuntimeError,"NO_MANUAL_RESUME_WITH_OPEN_POSITION"):
   eng.manual_resume_flat(s,t+F,"Server migrated")
 def test_manual_recovery_requires_flats_and_exact_source_outage_and_reason(self):
  s=eng.fresh_state(1000.)
  eng.halt(s,D,"PAPER_FATAL_RUN_EXCEPTION: MarketError: BINANCE_PUBLIC_DATA_UNAVAILABLE HTTP451")
  with self.assertRaisesRegex(ValueError,"REQUIRES_REASON"):
   eng.manual_resume_flat(s,D+F,"")
  self.assertTrue(eng.manual_resume_flat(s,D+F,"Moved to permitted market data host"))
  self.assertEqual(s["status"],"ACTIVE")
  self.assertEqual(s["wallet"]["target"],1000/3)
  self.assertEqual(s["journal"][-1]["kind"],"OPERATOR_MANUAL_PUBLIC_SOURCE_RESUME")
  eng.verify_full_journal(s)
 def test_manual_kill_switch_not_bypassable_by_source_recovery(self):
  s=eng.fresh_state(1000.)
  eng.halt(s,D,"MANUAL_KILL_SWITCH: user initiated")
  with self.assertRaisesRegex(RuntimeError,"NOT_SOURCE_OUTAGE"):
   eng.manual_resume_flat(s,D+F,"try")
 def test_missing_mark_during_open_position_fail_closed_and_preserves_position(self):
  s=fake_watch();t=D+shared.DAY_MS
  eng.open_paper(s,plan(t),t)
  class Missing:
   def server_ms(self):return t+F*2
   def closed_position_bars(self,*args):raise RuntimeError("Mark history missing")
  r=eng.on_poll(s,Missing())
  self.assertEqual(r["status"],"HALTED")
  self.assertIsNotNone(s["position"])
  self.assertEqual(len(s["closed_trades"]),0)
  eng.verify_full_journal(s)

class RunnerTests(unittest.TestCase):
 def test_offline_init_persists_without_network_or_keys(self):
  with tempfile.TemporaryDirectory() as d:
   a=types.SimpleNamespace(state_dir=d,initial_capital=1234.,
                           init_only=True,status=False,once=False,halt=None)
   self.assertEqual(runner.run(a),0)
   s=runner.read(pathlib.Path(d)/"state.json")
   self.assertAlmostEqual(s["wallet"]["reserve"],1234*2/3)
   self.assertEqual(s["mode"],"PAPER_NO_ORDERS")
   self.assertTrue((pathlib.Path(d)/"latest_status.md").is_file())
   a.init_only=False;a.status=True
   self.assertEqual(runner.run(a),0)
   self.assertEqual(len(runner.read(pathlib.Path(d)/"state.json")["journal"]),1)
 def test_manual_halt_survives_restart_and_cannot_auto_unlock(self):
  with tempfile.TemporaryDirectory() as d:
   a=types.SimpleNamespace(state_dir=d,initial_capital=1000.,
                           init_only=True,status=False,once=False,halt=None)
   self.assertEqual(runner.run(a),0)
   a.init_only=False;a.halt="Operator shut down"
   self.assertEqual(runner.run(a),2)
   a.halt=None;a.once=True
   self.assertEqual(runner.run(a),2)
   self.assertEqual(runner.read(pathlib.Path(d)/"state.json")["status"],"HALTED")

class MarketAdapterTests(unittest.TestCase):
 def test_actual_only_settled_funding_never_uses_forecast(self):
  called=[]
  def request(url):
   called.append(url)
   if "fundingRate" in url:return [{"symbol":"AAAUSDT","fundingTime":D+3600000,"fundingRate":"0.00021"}]
   raise ValueError(url)
  b=feed.BinancePublic(request=request)
  e=b.settled_funding("AAAUSDT",D,D+7200000)
  self.assertEqual(len(e),1)
  self.assertAlmostEqual(e[0]["rate"],.00021)
  self.assertIn("fundingRate",called[0])
  self.assertNotIn("premiumIndex",called[0])
 def test_missing_second_candle_not_rank_invented(self):
  b=feed.BinancePublic(request=lambda url:[])
  d=b._spot_daily("ABCUSDT",DAY,2)
  self.assertEqual(d,{})
 def test_mark_and_traded_5m_both_must_exist(self):
  def req(url):
   ts=D
   if "markPriceKlines" in url:return []
   if "klines" in url:return [[ts,"100","101","99","100","5",ts+299999]]
   raise AssertionError(url)
  b=feed.BinancePublic(request=req)
  with self.assertRaisesRegex(feed.MarketError,"MARK_OR_TRADES_GAP"):
   b._five("AAAUSDT",D,D)

if __name__=="__main__":unittest.main()
