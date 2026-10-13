#!/usr/bin/env python3
"""Bit浪浪 C | Paper trading shared P2 policy; no exchange account, no orders.

The *same imported functions* as the frozen research baseline are deliberately
used here: historical_pit_universe_v1.reconstruct/evolve_watchlist/hard_gates,
altcoin_historical_v1.three_setups/targets/find_turn, and fixed one-third wallet
constants from historical_pit_silo_v2. Not a new indicator or optimized rule.

Important P2 boundaries:
- Historical leader rank is UTC completed close-to-close, not rolling 24h API.
- Buy setup is checked on the LAST completed UTC daily candle.
- P2 uses FIRST valid confirmation in the next day, entered at NEXT 5m OPEN.
- The paper runner must process a current, newly-opened bar; missed setups
  after delayed GitHub schedule runs must NOT be filled retrospectively.
- No chart-label "accuracy" inferred from skipped P6 manual annotation.
"""
from __future__ import annotations
import datetime as dt
import math
import altcoin_historical_v1 as setups
import historical_pit_universe_v1 as pit
import historical_pit_silo_v2 as account

FIVE_MS=300000
DAY_MS=86400000
MAX_ENTRY_DELAY_MS=90000

def utc_day(ts_ms):
 return dt.datetime.fromtimestamp(ts_ms/1000,dt.timezone.utc).date()

def to_candle(row,ts):
 # Accept only public Binance OHLCV arrays actually timestamped at UTC open.
 if not isinstance(row,(list,tuple)) or len(row)<7:
  raise RuntimeError("PAPER_BAD_BINANCE_OHLCV_ARRAY")
 if int(row[0])!=ts:raise RuntimeError("PAPER_MISMATCHED_CANDLE_TIME")
 o,h,l,c,v=map(float,row[1:6])
 if not (all(math.isfinite(x) for x in (o,h,l,c,v)) and 0<l<=min(o,c)<=max(o,c)<=h and v>=0):
  raise RuntimeError("PAPER_INVALID_CLOSED_CANDLE")
 return {"t":ts,"o":o,"h":h,"l":l,"c":c,"v":v}

def rebuild_leader_day(day,spot_by_symbol,previous_watchlist):
 """100% frozen P2 reconstruct/evolve_watchlist. No current-day fixed 16 coins.

 spot_by_symbol maps historical day-open timestamps to *closed* spot daily bars;
 all active symbols must have at least the last two daily closes available
 for an exact all-market 2-completed-candle ranking on the live scan.
 """
 if "BTCUSDT" not in spot_by_symbol:raise RuntimeError("PAPER_BTC_MISSING")
 data={sym:{int(t):dict(v) for t,v in bars.items()} for sym,bars in spot_by_symbol.items()}
 snap=pit.reconstruct(data,day)
 existing={k:dict(v) for k,v in previous_watchlist.items()}
 pool=pit.evolve_watchlist(data,snap,day,existing)
 if len(snap["original_market_top10"])!=10 or len(pool)>pit.WATCHLIST_MAX:
  raise RuntimeError("PAPER_ORIGINAL_TOP10_OR_8_LEADER_INVARIANT")
 if any(x["admission_day"]>str(day) for x in pool.values()):
  raise RuntimeError("PAPER_FUTURE_LEADER_ADMISSION")
 return snap,pool

def daily_buy_candidates(snapshot,spot_by_symbol):
 """Frozen P2 watchlist and buy setup on last 90 completed UTC daily candles."""
 asof=dt.date.fromisoformat(snapshot["as_of_utc"][:10])-dt.timedelta(days=1)
 out={}
 for w in snapshot.get("watchlist",[]):
  if not w.get("market_temperature_pass_on_day"):continue
  symbol=w["symbol"]
  bars=pit.last_k(spot_by_symbol.get(symbol,{}),asof,90)
  if bars is None:continue
  signals=set(v[0] for v in setups.three_setups(bars,len(bars)-1))
  if not signals:continue
  out[symbol]={"symbol":symbol,"day":str(asof),
               "admission_day":w["admission_day"],
               "rank":w["rank_at_admission"],
               "pattern_types":sorted(signals),
               "history":bars}
 return out

def confirm_next_open(signal,five,marks,server_ms):
 """Original P2 find_turn with live-only no-retrospective-fill constraint."""
 curr=server_ms//FIVE_MS*FIVE_MS
 if not (0<=server_ms-curr<=MAX_ENTRY_DELAY_MS):
  return None,"paper_execution_window_passed"
 # five includes every 5m candle from UTC midnight through CURRENT opening;
 # current candle is NOT confirmed. Earlier candles MUST be fully closed.
 start=curr-(curr%DAY_MS)
 if not five or five[0]["t"]!=start or five[-1]["t"]!=curr:
  return None,"paper_5m_day_incomplete"
 if any(x["t"]!=start+i*FIVE_MS for i,x in enumerate(five)):
  return None,"paper_5m_history_gap"
 if any(x["t"] not in marks for x in five):
  return None,"paper_mark_history_gap"
 # Existing P2 routine returns the FIRST valid reversal in this day,
 # with next candle OPEN as its entry. Identical logic for history and live.
 turn=setups.find_turn(five,marks)
 if not turn:return None,"no_first_5m_turn_confirmation"
 if turn["ts"]!=curr:
  return None,"first_5m_turn_already_missed_no_retrofill"
 targets=setups.targets(signal["history"],len(signal["history"])-1,
                        turn["entry"],turn["stop"])
 if not targets:return None,"no_historical_two_resistances_average_3R"
 tp1,tp2,r1,r2=targets
 return {"symbol":signal["symbol"],"entry":turn,"tp1":tp1,"tp2":tp2,
         "r1":r1,"r2":r2,"admission_day":signal["admission_day"],
         "day":signal["day"],"rank":signal["rank"],
         "pattern_types":signal["pattern_types"]},None

def trade_leverage(entry,stop):
 distance=1-stop/entry
 if not 0<stop<entry or not .002<=distance<=.10:
  raise RuntimeError("PAPER_INVALID_STOP_DISTANCE_P2")
 leverage=min(account.STOP_BUDGET/distance,account.ALT_LEVERAGE_CAP)
 if leverage>5.0000001 or leverage*distance>account.STOP_BUDGET+1e-9:
  raise RuntimeError("PAPER_P2_LEVERAGE_RISK_BUDGET")
 return leverage

def ensure_finite(x,where):
 if not isinstance(x,(int,float)) or not math.isfinite(x):raise RuntimeError("PAPER_NONFINITE_"+where)
 return float(x)
