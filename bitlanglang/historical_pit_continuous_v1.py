#!/usr/bin/env python3
"""P1 continuous historical altcoin research backtest.

Inputs:
  historical_pit_universe_v1.json created across ONE continuous study window;
  official Binance historical spot daily OHLCV + historical USD-M 5m and mark.
No current-day fixed-coin universe. Historical daily raw top10 at point in time,
then three mandatory original leader gates, persistent ≤8 watchlist, three
buy setups, next-day 5m turning point and historical 3R resistance targets.

Hold trades ACROSS months/year boundaries. NO arbitrary 20-day exit.
Open positions at study end remain marked-to-market, NOT forced closed.
A data outage while holding invalidates the PnL simulation (fail-closed).
Costs are declared assumed roundtrip 20bp notional; funding is omitted.
"""
from __future__ import annotations
import collections,csv,datetime as dt,functools,json,math,pathlib,statistics as st
import historical_pit_universe_v1 as pit
import historical_pit_trade_v1 as tr
import altcoin_historical_v1 as old
ROOT=pathlib.Path(__file__).parent
FEE_TOTAL_BPS=20.0
PER_SIDE=FEE_TOTAL_BPS/20000.0
ONE_THIRD=1/3
MAX_LEVERAGE=5.0

def stamp_day(ts):
 return dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc).date()

def schedule(manifest):
 """Serial ordering must hold across month boundaries; no monthly reset."""
 stamps=[dt.date.fromisoformat(x["as_of_utc"][:10])-dt.timedelta(days=1) for x in manifest["snapshots"]]
 a=dt.date.fromisoformat(manifest["study_dates"][0]);b=dt.date.fromisoformat(manifest["study_dates"][1])
 expect=[a+dt.timedelta(days=n) for n in range((b-a).days+1)]
 if stamps!=expect:raise ValueError("HISTORICAL_DAILY_SNAPSHOTS_NONCONTIGUOUS")
 if not all(len(x["original_market_top10"])==10 and len(x["watchlist"])<=8 for x in manifest["snapshots"]):
  raise ValueError("HISTORICAL_LEADERBOARD_OR_WATCHLIST_INVALID")
 if len(manifest.get("warmup_snapshots",[]))!=pit.WATCHLIST_TTL_DAYS:
  raise ValueError("HISTORICAL_WATCHLIST_PREWINDOW_WARMUP_INCOMPLETE")
 return a,b

def portfolio_run(candidates,start,end,intra=old.intra):
 """Run one cash balance, one position, accumulating daily and intraday NAV.

 Candidate entry is already historical day+1 5m OPEN. Sorting candidate entry
 instants prevents filling next-trade cash before previous exit. Missing *future*
 5m archive while in an open position is an invalid simulation, not an ignored
 losing trade.
 """
 cash=1.0
 mark_nav={}
 observed_low_dd=0.0
 peak=1.0
 last_exit_ts=-1
 trades=[]
 skip=collections.Counter()
 open_at_end=None
 intraday_samples=0
 path=[]

 def record(ts,nav,low_nav=None):
  nonlocal peak,observed_low_dd,intraday_samples
  if not(math.isfinite(nav) and nav>0):raise RuntimeError("NAV insolvent or nonfinite")
  intraday_samples+=1
  peak=max(peak,nav)
  observed_low_dd=min(observed_low_dd,(nav/peak)-1)
  if low_nav is not None:
   observed_low_dd=min(observed_low_dd,(low_nav/peak)-1)
  day=str(stamp_day(ts))
  # Recording the latest NAV update per UTC day preserves intraday entry/exit.
  mark_nav[day]=nav

 for c in sorted(candidates,key=lambda x:(x["entry"]["ts"],x["rank"],x["symbol"])):
  ts=c["entry"]["ts"]
  day=stamp_day(ts)
  if day>end or day<start:
   skip["outside_continuous_study_window"]+=1;continue
  if open_at_end is not None:
   skip["already_has_open_position_at_study_end"]+=1;continue
  if ts<=last_exit_ts:
   skip["existing_position_blocks_entry"]+=1;continue
  s=c["symbol"]
  e=c["entry"];entry=e["entry"];stop=e["stop"];tp1=c["tp1"];tp2=c["tp2"]
  if not (entry>stop>0 and tp2>tp1>entry):raise RuntimeError("P1_INVALID_ENTRY_TARGETS")
  leverage=min(.1/(1-stop/entry),MAX_LEVERAGE)
  if leverage<=0 or leverage>MAX_LEVERAGE:raise RuntimeError("INVALID_LEVERAGE")
  starting_cash=cash
  notional=starting_cash*ONE_THIRD*leverage
  entry_fee=notional*PER_SIDE
  cash-=entry_fee
  pnl=-entry_fee
  remaining=1.0
  taken_first=False
  stop_now=stop
  legs=[]
  exit_ts=None
  day_cursor=day
  last_mark=None
  while day_cursor<=end:
   try:
    bars,marks=intra(s,day_cursor)
   except Exception as ex:
    # Once the position is OPEN, do not pretend to have sold or remove it.
    raise RuntimeError(f"FAIL_CLOSED_OPEN_POSITION_MARK_DATA {s} {day_cursor}: {type(ex).__name__} {ex}") from ex
   if len(bars)!=288 or any(bar["t"] not in marks for bar in bars):
    raise RuntimeError(f"FAIL_CLOSED_PARTIAL_FUTURES_MARK_DAY {s} {day_cursor}")
   for candle in bars:
    k=candle["t"]
    if k<ts:continue
    mk=marks[k]
    marklo=mk["l"];markclose=mk["c"]
    if not all(math.isfinite(z) and z>0 for z in (marklo,markclose,candle["o"],candle["h"])):
     raise RuntimeError(f"INVALID_FUTURES_KLINE {s} {day_cursor}")
    last_mark=markclose
    if marklo<=stop_now:
     # Mark triggers stop but a real market stop fills on traded book.
     fill_px=min(stop_now,candle["o"])
     frac=remaining
     gross=notional*frac*(fill_px/entry-1)
     fee=notional*frac*PER_SIDE
     cash+=gross-fee;pnl+=gross-fee
     legs.append({"time_utc":dt.datetime.fromtimestamp(k/1000,dt.timezone.utc).isoformat(),
                  "kind":"STOP_OR_BREAKEVEN","fraction":frac,"fill":fill_px,"mark_low":marklo})
     remaining=0.0;exit_ts=k
     record(k,cash,low_nav=cash)
     break
    if not taken_first and candle["h"]>=tp1:
     frac=.5
     gross=notional*frac*(tp1/entry-1)
     fee=notional*frac*PER_SIDE
     cash+=gross-fee;pnl+=gross-fee
     legs.append({"time_utc":dt.datetime.fromtimestamp(k/1000,dt.timezone.utc).isoformat(),
                  "kind":"TP1_HALF","fraction":frac,"fill":tp1})
     taken_first=True;remaining=.5;stop_now=entry
     # Same bar H/L order unknowable. Close residual at breakeven if mark low
     # already touched new stop in same 5m bar (conservative).
     if marklo<=entry:
      fee=notional*remaining*PER_SIDE
      cash-=fee;pnl-=fee
      legs.append({"time_utc":dt.datetime.fromtimestamp(k/1000,dt.timezone.utc).isoformat(),
                   "kind":"SAME_BAR_BREAKEVEN_AMBIGUITY_CONSERVATIVE","fraction":remaining,
                   "fill":entry})
      remaining=0.0;exit_ts=k
      record(k,cash,low_nav=cash)
      break
    if taken_first and candle["h"]>=tp2:
     frac=remaining
     gross=notional*frac*(tp2/entry-1)
     fee=notional*frac*PER_SIDE
     cash+=gross-fee;pnl+=gross-fee
     legs.append({"time_utc":dt.datetime.fromtimestamp(k/1000,dt.timezone.utc).isoformat(),
                  "kind":"TP2_FULL","fraction":frac,"fill":tp2})
     remaining=0.0;exit_ts=k
     record(k,cash,low_nav=cash)
     break
    nav=cash+notional*remaining*(markclose/entry-1)
    nav_low=cash+notional*remaining*(marklo/entry-1)
    record(k,nav,low_nav=nav_low)
   if exit_ts is not None:break
   day_cursor+=dt.timedelta(days=1)
  base={"symbol":s,"signal_day":c["day"],"admission_day":c.get("admission_day"),
        "original_rank_at_admission":c["rank"],"buy_points":c["pattern_types"],
        "entry_ts":ts,"entry_utc":dt.datetime.fromtimestamp(ts/1000,dt.timezone.utc).isoformat(),
        "entry_price":entry,"stop_initial":stop,"tp1":tp1,"tp2":tp2,
        "leverage":round(leverage,5),"notional_fraction_of_equity":round(notional/starting_cash,5),
        "portfolio_cash_at_entry":round(starting_cash,8),"exit_legs":legs}
  if exit_ts is None:
   if last_mark is None:raise RuntimeError("OPEN_POSITION_NO_MARK")
   open_at_end={**base,"remaining_fraction":remaining,
                "last_mark":last_mark,"unrealized_notional_pnl":notional*remaining*(last_mark/entry-1),
                "portfolio_nav_at_end":cash+notional*remaining*(last_mark/entry-1)}
  else:
   last_exit_ts=exit_ts
   trades.append({**base,"exit_utc":dt.datetime.fromtimestamp(exit_ts/1000,dt.timezone.utc).isoformat(),
                  "realized_portfolio_pnl":round(pnl,8),
                  "portfolio_cash_after_exit":round(cash,8),
                  "realized_return_on_start_cash_pct":round(pnl/starting_cash*100,4)})
  print("P1_TRADE",s,day,"closed" if exit_ts else "open",round(pnl,6),flush=True)

 daily=[]
 running=1.0
 dd=0.0;daily_peak=1.0
 for n in range((end-start).days+1):
  day=start+dt.timedelta(days=n)
  k=str(day)
  if k in mark_nav:running=mark_nav[k]
  daily_peak=max(daily_peak,running)
  dd=min(dd,running/daily_peak-1)
  daily.append({"date_utc":k,"nav":round(running,8),
                "drawdown_pct":round(100*(running/daily_peak-1),4)})
 if open_at_end:
  last=daily[-1]["nav"]
  if abs(last-open_at_end["portfolio_nav_at_end"])>1e-5:
   raise RuntimeError("OPEN_POSITION_FINAL_NAV_MISMATCH")
 gross_profit=sum(max(0,x["realized_portfolio_pnl"]) for x in trades)
 gross_loss=-sum(min(0,x["realized_portfolio_pnl"]) for x in trades)
 stats={"study_start":str(start),"study_end":str(end),
        "calendar_days":len(daily),"completed_trades":len(trades),
        "open_at_study_end":bool(open_at_end),
        "end_nav":daily[-1]["nav"],
        "cumulative_return_pct":round((daily[-1]["nav"]-1)*100,4),
        "max_daily_marked_drawdown_pct":round(100*dd,4),
        "max_observed_5m_mark_low_drawdown_pct":round(100*observed_low_dd,4),
        "win_rate_pct":round(100*sum(t["realized_portfolio_pnl"]>0 for t in trades)/len(trades),3) if trades else None,
        "profit_factor_realized":round(gross_profit/gross_loss,4) if gross_loss>0 else None,
        "intraday_mark_observations":intraday_samples,
        "rejected_candidates":dict(skip)}
 return {"stats":stats,"daily_nav":daily,"closed_trades":trades,"open_position":open_at_end}

def run():
 manifest=json.loads((ROOT/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 if manifest["status"]!="HISTORICAL_UNIVERSE_RECONSTRUCTED":raise RuntimeError("HISTORIC_UNIVERSE_NOT_VALIDATED")
 start,end=schedule(manifest)
 # Reading cache once per symbol avoids repeatedly decompressing an archive.
 daily_loader=functools.lru_cache(maxsize=256)(tr.cache_daily)
 signals,counts=tr.eligible_signals(manifest,loads=daily_loader)
 print("P1_BUY_SETUPS",len(signals),"stage_counts",dict(counts),flush=True)
 entries,rejected=tr.scan_entries(signals)
 print("P1_5M_ENTRIES",len(entries),"rejects",dict(rejected),flush=True)
 result=portfolio_run(entries,start,end)
 p={"version":"P1-continuous-altcoin-point-in-time-v1",
    "status":"RESEARCH_ONLY_NOT_FULL_MD_REPRODUCTION",
    "date_range_utc":manifest["study_dates"],
    "historical_universe_symbols":manifest["observed_historical_symbols_inventory_count"],
    "archive_files_verified":manifest["archives_loaded"],
    "selection":{"method":"daily point-in-time exchange-wide 1d close-to-close top10, not ex-post fixed coins",
                 "top10_original_without_replacement":True,
                 "three_leader_gates_mandatory":True,
                 "persistent_watchlist_limit":8,"prewindow_watchlist_warmup_days":30,
                 "counts":dict(counts)},
    "signal":{"buy_point_occurrences":len(signals),"conditional_5m_entries":len(entries),
              "entry_rejections":dict(rejected)},
    "execution":{"period_boundary_resets":0,"one_position_at_a_time":True,
                 "funding_rates_included":False,"liquidation_included":False,
                 "entry_fee_bps":FEE_TOTAL_BPS/2,"exit_fee_bps":FEE_TOTAL_BPS/2,
                 "forced_exit_after_20_days":False,
                 "mark_stop_and_same_candle_stop_first":True,
                 "three_buy_points_are_research_proxies":True,
                 **result["stats"],
                 "open_position":result["open_position"]},
    "limitations":["Spot monthly daily close return is an approximation to exact historical 24h rolling ticker",
                   "USDT symbol inventory may include market types not appropriate for original leader method",
                   "Missing funding-rate cash flows and futures margin liquidation",
                   "No position impact, order-book slippage, intraday best-bid/ask or contract-state reconstruction",
                   "Daily watchlist expiry 30d, width35%, clearance8%, start volume1.2x are research proxies",
                   "Historical resistance 2+2 and 3R selection may reject otherwise tradable leaders",
                   "5m bar ambiguous order resolves conservatively; actual fills not guaranteed",
                   "2026 previously inspected in earlier research; NOT pristine unseen test"]}
 (ROOT/"historical_pit_continuous_v1.json").write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf8")
 with (ROOT/"historical_pit_continuous_trades.csv").open("w",newline="",encoding="utf8") as f:
  columns=["symbol","admission_day","signal_day","original_rank_at_admission","buy_points","entry_utc","entry_price",
            "stop_initial","tp1","tp2","leverage","portfolio_cash_at_entry","exit_utc",
            "realized_portfolio_pnl","portfolio_cash_after_exit","realized_return_on_start_cash_pct"]
  w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
  for trade in result["closed_trades"]:
   w.writerow({key:(json.dumps(trade[key],ensure_ascii=False) if key=="buy_points" else trade.get(key))
               for key in columns})
 with (ROOT/"historical_pit_continuous_nav.csv").open("w",newline="",encoding="utf8") as f:
  w=csv.DictWriter(f,fieldnames=["date_utc","nav","drawdown_pct"]);w.writeheader();w.writerows(result["daily_nav"])
 s=result["stats"]
 md=["# Bit浪浪P1｜历史全市场选币连续回测验收报告","",
     "**旧16币固定池与53笔结果不得作为原策略业绩。当前为原MD量化研究代理，不批准实盘。**","",
     f"样本：{start}—{end}，连续 {s['calendar_days']} 日；历史发现币种 {p['historical_universe_symbols']}，已核验月归档 {p['archive_files_verified']} 份。",
     "历史当时日K涨幅前10（不替补）→ 三大龙头硬门槛 → 最高8个观察币（跨月保存）→ 三类买点 → 次日5m入场。",
     "账户与仓位在全部日期连续推进，**不跨月清零**；持仓没有额外20日强制平仓，样本期末未平仓以最后历史mark估值。",
     "",
     "| 核心指标 | 结果 |","|---|---:|",
     f"| 当时历史原前十席位 | {counts.get('raw_topten_member_days',0)} |",
     f"| 当日新通过三个龙头硬门槛 | {counts.get('three_hard_gates_qualified',0)} |",
     f"| 观察池币日 | {counts.get('watchlist_member_days',0)} |",
     f"| 三买点候选 | {len(signals)} |",
     f"| 5m+目标3R合法候选 | {len(entries)} |",
     f"| 完成交易 | {s['completed_trades']} |",
     f"| 期末未平仓 | {'有' if s['open_at_study_end'] else '无'} |",
     f"| 总收益（期末持仓已按mark估值） | {s['cumulative_return_pct']:+.3f}% |",
     f"| 逐日盯市最大回撤 | {s['max_daily_marked_drawdown_pct']:.3f}% |",
     f"| 已观察5m标记最低价估算回撤 | {s['max_observed_5m_mark_low_drawdown_pct']:.3f}% |",
     f"| 胜率（已平仓） | {s['win_rate_pct'] if s['win_rate_pct'] is not None else '—'} |",
     "",
     "## 数据边界","",
     "- 2025—2026年已部分观察过，不能将2026视作完全未见的盲测。",
     "- 历史涨幅榜是UTC收盘到收盘的24小时涨幅，不是精确盘中实时榜。",
     "- 原作者主观形态仍使用公开量化代理；观察池30天限期为新增研究参数。",
     "- 手续费与滑点20bp为假设，未包含资金费率、强平或成交冲击。",
     "- 有任何已开仓持仓期间的历史5分钟合约mark缺失，整个回测失败而不是跳过亏损记录。",
     "- 最大回撤基于5分钟标记最低价估算，仍不能替代逐笔实际成交历史。",
     "",
     "## 阶段决策","",
     "本报告是连续选币/持仓/账户P1证据，不等于完整原MD实现或Alpha成立。"]
 (ROOT/"historical_pit_continuous_v1.md").write_text("\n".join(md)+"\n",encoding="utf8")
 print("P1_CONTINUOUS_ACCEPTED",s["calendar_days"],s["completed_trades"],s["cumulative_return_pct"],flush=True)

if __name__=="__main__":run()
