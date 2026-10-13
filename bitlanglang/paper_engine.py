#!/usr/bin/env python3
"""C Paper account/state machine | no keys, no orders, no real wallet.

Replay original P2 stop-first -> TP1 half -> break-even -> TP2, actual Binance
5m Mark low, P8 settled funding rate, and isolated 1/3 collateral + 2/3 reserve
+ profit-sweep/loss-replenishment + wealth-doubling tiers.

Durable JSON state includes full hash-chained append-only journal, admission
pool, daily signal history, position legs, funding settlements, daily net NAV.
One entry per instant; process each completed 5m bar ONCE. Crash/restart
replays are idempotent. Missing Klines or marks while holding -> HALTED,
never silently fill in time-series with synthetic candles.

IMPORTANT parity: P2 5m OHLC conservative paper fills are NOT actual Binance
orders, cannot guarantee quoted limits or overnight 5m stops, and GitHub
Actions 5m cron is best effort. Backtest's 20bp roundtrip remains a
hypothetical 10bp PER SIDE cost; funding uses confirmed public settlements.
"""
from __future__ import annotations
import copy,datetime as dt,hashlib,json,math,time
import paper_shared as ps

VERSION="bitlanglang-paper-C-P2-P8-v1"
COST=ps.account.SIDE_COST
MAX_JOURNAL=20000

def iso(ts):
 return dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc).isoformat()

def fresh_state(starting_capital=10000.,server_ms=0):
 value=ps.ensure_finite(starting_capital,"CAPITAL")
 if value<=0:raise ValueError("PAPER_CAPITAL_MUST_BE_POSITIVE")
 return {"schema":VERSION,"mode":"PAPER_NO_ORDERS",
         "status":"ACTIVE","created_at_utc":iso(server_ms) if server_ms else None,
         "start_capital":value,
         "wallet":{"target":value/3,"sleeve":value/3,"reserve":value*2/3,
                   "tier":0,"milestone":value,"peak_nav":value,"max_drawdown_pct":0.},
         "watchlist":{},"snapshot":None,"latest_daily_day":None,
         "first_collected_daily_day":None,"signals":{},
         "position":None,"closed_trades":[],"journal":[],"journal_sha256":"0"*64,
         "next_event_seq":1,"last_poll_ms":0,"last_mark_nav":value,
         "last_mark_utc":None,"last_error":None,"blocked_entries":[],
         "market_provenance":None,"limits":{"max_one_position":1,"alt_max_leverage":5,
           "max_entry_age_ms":ps.MAX_ENTRY_DELAY_MS,
           "funding_settlement_policy":"5m_MARK_OPEN_BEFORE_TP_STOP",
           "futures_stop_policy":"MARK_LOW_STOP_BEFORE_TP",
           "cost_per_side_bps":COST*10000,
           "P2_original_daily_rank":"ALL_SPOT_USDT_UTC_CLOSE_TO_CLOSE",
           "historical_P2_parameter_proxies_are_not_original_MD_numbers":True}}

def require_state(s):
 if s.get("schema")!=VERSION or s.get("mode")!="PAPER_NO_ORDERS":
  raise RuntimeError("PAPER_STATE_SCHEMA_MISMATCH_NO_AUTO_MIGRATION")
 w=s["wallet"]
 for field in ("target","sleeve","reserve","milestone","peak_nav"):
  ps.ensure_finite(w[field],field)
 if w["target"]<=0 or w["sleeve"] < -1e-7 or w["reserve"]< -1e-7:
  raise RuntimeError("PAPER_ACCOUNT_NEGATIVE_OR_BAD_TARGET")
 if s["status"] not in ("ACTIVE","HALTED"):raise RuntimeError("PAPER_UNKNOWN_STATUS")
 if len(s["watchlist"])>8:raise RuntimeError("PAPER_WATCHLIST_OVER_8")
 if len(s["closed_trades"])>100000:raise RuntimeError("PAPER_UNBOUNDED_HISTORY")
 if s.get("next_event_seq")!=len(s["journal"])+1:
  raise RuntimeError("PAPER_AUDIT_SEQ_CORRUPT")
 if len(s["journal"])>MAX_JOURNAL:raise RuntimeError("PAPER_JOURNAL_CAP_REQUIRES_CHECKPOINT")
 # Every event is hash linked and cannot be silently modified without audit detection.
 if s["journal"]:
  if s["journal"][-1]["sha256"]!=s["journal_sha256"]:
   raise RuntimeError("PAPER_JOURNAL_TAIL_HASH_MISMATCH")
 pos=s.get("position")
 if pos and not (0<pos["remaining"]<=1 and pos["symbol"].endswith("USDT")
                 and pos["entry_price"]>0 and pos["stop"]>0
                 and 0<pos["leverage"]<=5.0000001):
  raise RuntimeError("PAPER_CORRUPT_POSITION")
 return s

def audit(s,kind,ts,**payload):
 if len(s["journal"])>=MAX_JOURNAL:raise RuntimeError("PAPER_JOURNAL_FULL_STOP")
 data={"seq":s["next_event_seq"],"kind":kind,"utc":iso(ts),
       "payload":payload,"prev_sha256":s["journal_sha256"]}
 digest=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                                  allow_nan=False).encode()).hexdigest()
 data["sha256"]=digest
 s["journal"].append(data)
 s["journal_sha256"]=digest
 s["next_event_seq"]+=1
 return data

def verify_full_journal(s):
 last="0"*64
 for i,e in enumerate(s["journal"],1):
  if e["seq"]!=i or e["prev_sha256"]!=last:
   raise RuntimeError("PAPER_JOURNAL_CHAIN_BROKEN")
  clean={k:v for k,v in e.items() if k!="sha256"}
  actual=hashlib.sha256(json.dumps(clean,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                                  allow_nan=False).encode()).hexdigest()
  if e["sha256"]!=actual:raise RuntimeError("PAPER_JOURNAL_MUTATED")
  last=actual
 if last!=s["journal_sha256"]:raise RuntimeError("PAPER_JOURNAL_CHAIN_TAIL_NOT_EQUAL")
 return True

def wallet_total(s):
 w=s["wallet"]
 return w["sleeve"]+w["reserve"]

def mark_equity(s,mark_price=None,ts=None):
 pos=s["position"]
 wealth=wallet_total(s)
 if pos and mark_price is not None:
  wealth+=pos["notional"]*pos["remaining"]*(mark_price/pos["entry_price"]-1)
 if wealth<=0 or not math.isfinite(wealth):
  raise RuntimeError("PAPER_TOTAL_EQUITY_NONPOSITIVE_STOP")
 w=s["wallet"]
 w["peak_nav"]=max(w["peak_nav"],wealth)
 w["max_drawdown_pct"]=min(w["max_drawdown_pct"],
                           (wealth/w["peak_nav"]-1)*100)
 s["last_mark_nav"]=round(wealth,9)
 if ts is not None:s["last_mark_utc"]=iso(ts)
 return wealth

def set_daily_snapshot(s,snap,pool,signals,details,ts):
 require_state(s)
 day=ps.utc_day(ts)
 expected=(day-dt.timedelta(days=1)).isoformat()
 if snap["as_of_utc"][:10]!=day.isoformat():
  raise RuntimeError("PAPER_DAILY_SNAPSHOT_ASOF_WRONG_DAY")
 if s["latest_daily_day"]==expected:return False
 if s["latest_daily_day"] and (dt.date.fromisoformat(expected)-dt.date.fromisoformat(s["latest_daily_day"])).days!=1:
  raise RuntimeError("PAPER_MISSED_DAILY_WATCHLIST_REPLAY_UNAVAILABLE")
 if len(pool)>8:raise RuntimeError("PAPER_WATCHLIST_TOO_LARGE")
 if any(v["day"]!=expected for v in signals.values()):raise RuntimeError("PAPER_SIGNAL_FUTURE_OR_STALE")
 if s.get("first_collected_daily_day") is None:
  s["first_collected_daily_day"]=expected
 s["watchlist"]=pool
 s["snapshot"]={"as_of_utc":snap["as_of_utc"],
                "original_market_top10":snap["original_market_top10"],
                "watchlist":snap["watchlist"],
                "watchlist_removals":snap["watchlist_removals"]}
 s["signals"]=signals
 s["market_provenance"]=details
 s["latest_daily_day"]=expected
 audit(s,"DAILY_FULL_MARKET_P2_SNAPSHOT",ts,closed_utc_day=expected,
       original_top10=[x["symbol"] for x in snap["original_market_top10"]],
       eligible_watchlist=sorted(pool),
       qualified_buy_candidate_symbols=sorted(signals),
       market_data=details)
 return True

def _position(s):
 if not s["position"]:raise RuntimeError("PAPER_NO_POSITION")
 return s["position"]

def open_paper(s,c,ts):
 require_state(s)
 if s["status"]!="ACTIVE":return False
 if s["position"] is not None:raise RuntimeError("PAPER_SINGLE_POSITION_ONLY")
 if ts!=int(c["entry"]["ts"]):raise RuntimeError("PAPER_ENTRY_NOT_NEXT_BAR_OPEN")
 if s["latest_daily_day"]!=c["day"]:raise RuntimeError("PAPER_NOT_PREVIOUS_COMPLETED_DAILY_SIGNAL")
 if c["symbol"] not in s["signals"]:raise RuntimeError("PAPER_SYMBOL_NOT_IN_QUALIFIED_WATCHLIST")
 if s["signals"][c["symbol"]]["admission_day"]!=c["admission_day"]:
  raise RuntimeError("PAPER_ADMISSION_NOT_VERIFIED")
 w=s["wallet"]
 if abs(w["sleeve"]-w["target"])>1e-6:raise RuntimeError("PAPER_FIXED_SLEEVE_NOT_READY")
 price=c["entry"]["entry"];stop=c["entry"]["stop"]
 tp1,tp2=c["tp1"],c["tp2"]
 if not 0<stop<price<tp1<tp2:raise RuntimeError("PAPER_INVALID_TP_STOP_PRICE_ORDER")
 lev=ps.trade_leverage(price,stop)
 notional=w["sleeve"]*lev
 entry_fee=notional*COST
 if entry_fee>=w["sleeve"]:raise RuntimeError("PAPER_ACCOUNT_FEE_EXCEEDS_SLEEVE")
 w["sleeve"]-=entry_fee
 s["position"]={"symbol":c["symbol"],"entry_ts":ts,"entry_utc":iso(ts),
                 "signal_day":c["day"],"admission_day":c["admission_day"],
                 "pattern_types":c["pattern_types"],"rank_at_admission":c["rank"],
                 "entry_price":price,"initial_stop":stop,"stop":stop,
                 "tp1":tp1,"tp2":tp2,"leverage":lev,"notional":notional,
                 "initial_sleeve_target":w["target"],
                 "total_wealth_before":wallet_total(s)+entry_fee,
                 "remaining":1.,"tp1_hit":False,"gross_realized":0.,
                 "fees":entry_fee,"funding_cashflow":0.,"funding_seen_ms":[],
                 "funding_late_records":0,"legs":[],"last_processed_bar_ts":ts-ps.FIVE_MS,
                 "last_funding_observation_ms":ts,"opened_at_next_5m_bar":True}
 audit(s,"PAPER_OPEN",ts,symbol=c["symbol"],entry=price,stop=stop,
       tp1=tp1,tp2=tp2,leverage=lev,notional=notional,
       entry_fee=entry_fee,entry_signal_utc_day=c["day"],
       original_daily_rank=c["rank"],buy_points=c["pattern_types"])
 mark_equity(s,price,ts)
 return True

def _settle_sleeve(s,ts,symbol):
 w=s["wallet"]
 before=wallet_total(s)
 target=w["target"]
 if w["sleeve"]>target+1e-9:
  v=w["sleeve"]-target
  w["sleeve"]-=v;w["reserve"]+=v
  audit(s,"PROFIT_SWEEP_TO_RESERVE",ts,symbol=symbol,amount=v)
 elif w["sleeve"]<target-1e-9:
  want=target-w["sleeve"]
  move=min(w["reserve"],want)
  w["sleeve"]+=move;w["reserve"]-=move
  audit(s,"LOSS_REPLENISH_FROM_RESERVE",ts,symbol=symbol,amount=move,
        shortfall=max(0.,want-move))
  if move+1e-9<want:
   s["status"]="HALTED"
   s["last_error"]="RESERVE_EXHAUSTED_REQUIRE_MANUAL_REVIEW"
   audit(s,"RESERVE_EXHAUSTED_STOP",ts,symbol=symbol)
 while s["status"]=="ACTIVE" and wallet_total(s)>=2*w["milestone"]-1e-9:
  w["milestone"]*=2
  w["tier"]+=1
  w["target"]*=2
  delta=w["target"]-w["sleeve"]
  if delta>w["reserve"]+1e-9:
   raise RuntimeError("PAPER_CAPITAL_TIER_NOT_FUNDED")
  w["sleeve"]+=delta;w["reserve"]-=delta
  audit(s,"CAPITAL_TIER_DOUBLED",ts,symbol=symbol,amount=delta,
        tier=w["tier"],target=w["target"],total_wealth_threshold=w["milestone"])
 if abs(wallet_total(s)-before)>1e-7:raise RuntimeError("PAPER_CASH_CREATED_OR_DESTROYED_BY_TRANSFER")

def _close(s,ts):
 pos=_position(s);symbol=pos["symbol"]
 before=pos["total_wealth_before"]
 net=pos["gross_realized"]-pos["fees"]+pos["funding_cashflow"]
 _settle_sleeve(s,ts,symbol)
 after=wallet_total(s)
 if abs(after-before-net)>1e-6:
  raise RuntimeError(f"PAPER_FULL_CLOSE_CASH_CONSERVATION_FAIL {after-before-net}")
 summary={k:v for k,v in pos.items() if k not in ("funding_seen_ms",)}
 summary.update({"exit_utc":iso(ts),"exit_ts":ts,"trade_net_pnl":net,
                 "reserve_after":s["wallet"]["reserve"],
                 "sleeve_after":s["wallet"]["sleeve"],
                 "total_wealth_after":after,"conservation_delta":after-before-net})
 s["closed_trades"].append(summary)
 s["position"]=None
 audit(s,"PAPER_TRADE_CLOSED",ts,symbol=symbol,legs=pos["legs"],
       net_pnl=net,total_after=after,tier=s["wallet"]["tier"],
       funding_cash=pos["funding_cashflow"])
 mark_equity(s,None,ts)

def _leg(s,pos,ts,reason,frac,fill):
 n=pos["notional"];entry=pos["entry_price"]
 realized=n*frac*(fill/entry-1)
 fee=n*frac*COST
 s["wallet"]["sleeve"]+=realized-fee
 pos["gross_realized"]+=realized;pos["fees"]+=fee
 pos["remaining"]-=frac
 pos["legs"].append({"ts":ts,"reason":reason,"fraction":frac,"fill":fill})
 audit(s,"PAPER_POSITION_LEG",ts,symbol=pos["symbol"],
       reason=reason,fraction=frac,fill=fill,
       pnl_before_cost=realized,exit_cost=fee)

def _apply_funding(s,pos,bar,marks,events):
 # Events may become available from REST after the 5m interval closed;
 # they are then conservatively booked NOW and flagged as late, never
 # fabricated from estimated nextFundingTime.
 t=bar["t"]
 remaining=[]
 for e in events:
  fts=int(e["t"])
  if fts<=pos["entry_ts"] or fts in pos["funding_seen_ms"]:continue
  if fts>=t+ps.FIVE_MS:continue
  rate=float(e["rate"])
  if not math.isfinite(rate) or abs(rate)>.20:
   raise RuntimeError("PAPER_INVALID_SETTLED_FUNDING_RATE")
  late=fts<t
  payment=-pos["notional"]*pos["remaining"]*(marks[t]["o"]/pos["entry_price"])*rate
  s["wallet"]["sleeve"]+=payment
  pos["funding_cashflow"]+=payment
  pos["funding_seen_ms"].append(fts)
  if late:pos["funding_late_records"]+=1
  audit(s,"OFFICIAL_SETTLED_FUNDING",t,symbol=pos["symbol"],
        official_settlement_time=iso(fts),rate=rate,
        paper_mark_open_approx=marks[t]["o"],
        position_fraction=pos["remaining"],
        cashflow=payment,late_record=late,
        settlement_before_same_bar_stop_tp=True)
  remaining.append(e)
 return remaining

def process_closed_bars(s,bars,marks,funding_events=None):
 """Process strictly contiguous unseen closed 5m candles, in time order.

 If REST source missing while in position, raise; caller durably HALTs state.
 Not allowed to restart by inventing a gap fill or skipping a Mark candle.
 """
 require_state(s)
 if s["position"] is None:return 0
 pos=s["position"]
 if not bars:return 0
 unseen=[b for b in bars if b["t"]>pos["last_processed_bar_ts"]]
 if not unseen:return 0
 expected=pos["last_processed_bar_ts"]+ps.FIVE_MS
 if unseen[0]["t"]!=expected:raise RuntimeError("PAPER_MISSING_HISTORICAL_FUTURES_CANDLE")
 if any(b["t"]!=expected+i*ps.FIVE_MS for i,b in enumerate(unseen)):
  raise RuntimeError("PAPER_NONCONSECUTIVE_RECOVERY_BARS")
 events=sorted(funding_events or [],key=lambda x:int(x["t"]))
 seen_ts={int(x["t"]) for x in events}
 if len(events)!=len(seen_ts):raise RuntimeError("PAPER_DUPLICATE_SETTLED_FUNDING_API")
 for b in unseen:
  pos=s["position"]
  if pos is None:break
  t=b["t"]
  if t not in marks:raise RuntimeError("PAPER_FUTURES_MARK_KLINE_MISSING")
  mk=marks[t]
  for f in ("o","h","l","c"):
   if not (math.isfinite(float(mk[f])) and float(mk[f])>0):
    raise RuntimeError("PAPER_BAD_MARK_PRICE")
  _apply_funding(s,pos,b,marks,events)
  pos["last_processed_bar_ts"]=t
  active_stop=pos["stop"]
  if mk["l"]<=active_stop:
   fill=min(active_stop,b["o"])
   _leg(s,pos,t,"MARK_STOP",pos["remaining"],fill)
  else:
   if not pos["tp1_hit"] and b["h"]>=pos["tp1"]:
    _leg(s,pos,t,"TP1_HALF",.5,pos["tp1"])
    pos["tp1_hit"]=True
    pos["stop"]=pos["entry_price"]
    if mk["l"]<=pos["entry_price"]:
     # Follow frozen P2: conservative same-bar TP1 and break-even stop.
     _leg(s,pos,t,"TP1_SAME_BAR_CONSERVATIVE_BREAKEVEN",pos["remaining"],pos["entry_price"])
   if pos["remaining"]>0 and pos["tp1_hit"] and b["h"]>=pos["tp2"]:
    _leg(s,pos,t,"TP2_EXIT",pos["remaining"],pos["tp2"])
  if pos["remaining"]<=1e-10:_close(s,t)
  else:mark_equity(s,mk["c"],t)
 return len(unseen)

def halt(s,ts,reason):
 if s["status"]=="HALTED":return
 s["status"]="HALTED";s["last_error"]=str(reason)[:350]
 audit(s,"FAIL_CLOSED_MANUAL_INTERVENTION",ts,reason=s["last_error"])

def manual_resume_flat(s,ts,reason):
 """Manual, explicitly audited recovery from PUBLIC source outage only.

 No permission to reset a real/open risk, skip missing 5m bars, or clear
 reserve-exhausted HALTs. A wallet can only resume if no active position.
 A missed prior UTC-day watchlist update requires a separate validated
 historical replay instead of simply jumping to today's top ten.
 """
 require_state(s)
 if s["status"]!="HALTED":raise RuntimeError("PAPER_RESUME_ONLY_IF_HALTED")
 if s["position"] is not None:raise RuntimeError("PAPER_NO_MANUAL_RESUME_WITH_OPEN_POSITION")
 err=s.get("last_error") or ""
 if not any(k in err for k in ("BINANCE_PUBLIC_DATA_UNAVAILABLE",
                              "PUBLIC_EXCHANGE_UNAVAILABLE","POSITION_MARK_SERVER_UNAVAILABLE")):
  raise RuntimeError("PAPER_HALT_REASON_IS_NOT_SOURCE_OUTAGE")
 if s["latest_daily_day"] is not None:
  previous=dt.date.fromisoformat(s["latest_daily_day"])
  today=ps.utc_day(ts)
  if (today-previous).days>2:
   raise RuntimeError("PAPER_STALE_DAILY_LEADER_POOL_REQUIRES_REPLAY")
 if not reason or not reason.strip():
  raise ValueError("PAPER_MANUAL_RESUME_REQUIRES_REASON")
 s["status"]="ACTIVE";s["last_error"]=None
 audit(s,"OPERATOR_MANUAL_PUBLIC_SOURCE_RESUME",ts,reason=reason.strip(),
       no_open_position=True,not_an_account_reset=True)
 return True

def on_poll(s,market,server_ms=None):
 """One deterministic public-data iteration; caller saves result atomically.

 Nonexistent account API or Binance data outage never places real orders.
 Position replay is FIRST. On open-position missing market data HALT because
 subsequent ledger states cannot be safely reconstructed.
 On daily data outage while FLAT, report no new entries and keep state.
 """
 require_state(s)
 if s["status"]!="ACTIVE":return {"status":s["status"],"reason":s["last_error"],"new_events":0}
 before=len(s["journal"])
 try:
  now=market.server_ms() if server_ms is None else server_ms
 except Exception as exc:
  # Startup/public endpoint 451/outage while FLAT is NOT a liquidation or
  # unrecoverable account corruption. Disable entries, keep account and
  # watchlist, and retry when the host can lawfully access Binance.
  # With an OPEN position we cannot observe Mark/stop, so HALT.
  host_now=int(time.time()*1000)
  if s["position"] is not None:
   halt(s,host_now,f"POSITION_MARK_SERVER_UNAVAILABLE: {type(exc).__name__}: {exc}")
   return {"status":"HALTED","reason":s["last_error"],
           "new_events":len(s["journal"])-before}
  s["last_error"]=f"PUBLIC_EXCHANGE_UNAVAILABLE_NO_ENTRY: {type(exc).__name__}: {exc}"[:380]
  s["last_poll_ms"]=host_now
  audit(s,"PUBLIC_MARKET_OUTAGE_FLAT_NO_ORDER",host_now,reason=s["last_error"])
  return {"status":"DATA_UNAVAILABLE_NO_TRADE","reason":s["last_error"],
          "new_events":len(s["journal"])-before}
 if s["last_poll_ms"] and now<s["last_poll_ms"]:
  halt(s,now,"SYSTEM_CLOCK_MOVED_BACKWARDS")
  return {"status":"HALTED","reason":s["last_error"],"new_events":len(s["journal"])-before}
 pos=s["position"]
 if pos:
  try:
   bars,marks=market.closed_position_bars(pos["symbol"],pos["last_processed_bar_ts"],now)
   # Funding history from ORIGINAL entry, so delayed publication can still be
   # deduplicated against recorded official timestamps.
   funding=market.settled_funding(pos["symbol"],pos["entry_ts"],now)
   process_closed_bars(s,bars,marks,funding)
  except Exception as exc:
   halt(s,now,f"OPEN_POSITION_HISTORY_OR_FUNDING_GAP: {type(exc).__name__}: {exc}")
   return {"status":"HALTED","reason":s["last_error"],"new_events":len(s["journal"])-before}
 # Today daily snapshot is computed from PRIOR completed UTC day
 day=ps.utc_day(now)-dt.timedelta(days=1)
 if s["latest_daily_day"]!=str(day):
  try:
   snap,pool,sigs,proof=market.ranked_daily_snapshot(day,s["watchlist"])
   set_daily_snapshot(s,snap,pool,sigs,proof,now)
  except Exception as exc:
   # Never invent today's all-market daily ranking. Position already replayed.
   s["last_error"]=f"DAILY_SELECTION_NOT_VERIFIED_NO_NEW_ENTRY: {type(exc).__name__}: {exc}"[:380]
   s["last_poll_ms"]=now
   audit(s,"DAILY_RANKING_FAIL_CLOSED_NO_ENTRY",now,reason=s["last_error"])
   if "MISSED_DAILY_WATCHLIST" in str(exc):halt(s,now,s["last_error"])
   return {"status":s["status"],"reason":s["last_error"],
           "new_events":len(s["journal"])-before}
 s["last_poll_ms"]=now
 s["last_error"]=None
 if s["position"] is not None or s["status"]=="HALTED":
  return {"status":s["status"],"new_events":len(s["journal"])-before}
 if not s["signals"]:
  return {"status":"FLAT_NO_DAILY_BUY_SETUP","new_events":len(s["journal"])-before}
 if now%ps.FIVE_MS>ps.MAX_ENTRY_DELAY_MS:
  return {"status":"FLAT_ENTRY_BAR_TOO_OLD","new_events":len(s["journal"])-before}
 try:
  allowed=market.active_usdm_symbols()
 except Exception as exc:
  s["last_error"]=f"NO_FUTURES_TRADING_STATUS {exc}"
  return {"status":"FLAT_FUTURES_STATUS_UNKNOWN","new_events":len(s["journal"])-before}
 candidates=[]
 skip={}
 for sym,c in sorted(s["signals"].items()):
  if sym not in allowed:
   skip[sym]="FUTURES_NOT_TRADING_NO_PAPER_ENTRY"
   continue
  try:
   candles,marks=market.candidate_5m_day(sym,now)
   plan,reason=ps.confirm_next_open(c,candles,marks,now)
  except Exception as exc:
   plan,reason=None,f"FUTURES_CANDIDATE_DATA_FAIL_CLOSED_{type(exc).__name__}: {exc}"
  if plan:candidates.append(plan)
  elif reason:skip[sym]=reason
 s["blocked_entries"]=[{"symbol":x,"reason":y} for x,y in sorted(skip.items())]
 if not candidates:
  return {"status":"FLAT_WATCHING_5M","new_events":len(s["journal"])-before}
 # P2: same 5m entry time, lowest original admission rank then symbol.
 choice=sorted(candidates,key=lambda x:(x["entry"]["ts"],x["rank"],x["symbol"]))[0]
 opened=open_paper(s,choice,choice["entry"]["ts"])
 return {"status":"PAPER_OPENED" if opened else "NO_ORDER",
         "symbol":choice["symbol"],"new_events":len(s["journal"])-before}

def printable_status(s):
 require_state(s)
 return {"mode":s["mode"],"strategy_version":s["schema"],
         "status":s["status"],"latest_completed_utc_day":s["latest_daily_day"],
         "leaders_in_pool":list(s["watchlist"]),
         "potential_daily_setup_symbols":list(s["signals"]),
         "cold_start_pool_warmup_complete":bool(s.get("first_collected_daily_day") and
           s["latest_daily_day"] and
           (dt.date.fromisoformat(s["latest_daily_day"])-
            dt.date.fromisoformat(s["first_collected_daily_day"])).days>=ps.pit.WATCHLIST_TTL_DAYS),
         "cold_start_note":"Historical leaders admitted before paper startup are not reconstructed; observe 30 consecutive closed days for complete P2 30d pool coverage.",
         "open_symbol":s["position"]["symbol"] if s["position"] else None,
         "closed_trades":len(s["closed_trades"]),
         "initial_paper_USDT":s["start_capital"],
         "sleeve_collateral_paper_USDT":round(s["wallet"]["sleeve"],4),
         "external_reserve_paper_USDT":round(s["wallet"]["reserve"],4),
         "sleeve_target_paper_USDT":round(s["wallet"]["target"],4),
         "wealth_tier":s["wallet"]["tier"],
         "equity_paper_USDT_last_mark":round(s["last_mark_nav"],4),
         "max_drawdown_pct_observed":round(s["wallet"]["max_drawdown_pct"],4),
         "last_mark_utc":s["last_mark_utc"],
         "last_poll_ms":s["last_poll_ms"],
         "last_error":s["last_error"],"journal_events":len(s["journal"]),
         "paper_only_no_binance_orders":True}
