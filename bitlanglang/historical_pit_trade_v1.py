#!/usr/bin/env python3
"""Execution audit from time-stamped historical full-market leaderboard.

NO current-day fixed 16-coin selection. Every candidate must have ranked
in the ORIGINAL date's top ten and passed all three independent leader gates.
Signals come from CLOSED prior-day candles; 5m entry is next candle OPEN.
No claim of final strategy validity if a gate is a research approximation.
"""
from __future__ import annotations
import collections,csv,datetime as dt,json,pathlib
import historical_pit_universe_v1 as pit
import altcoin_historical_v1 as old
ROOT=pathlib.Path(__file__).parent

def cache_daily(symbol):
 cache=pit.CACHE/symbol
 if not cache.is_dir():return {}
 d={}
 for zipfile in sorted(cache.glob(symbol+"-1d-*.zip")):
  name=zipfile.name.removesuffix(".zip")
  try:y,m=map(int,name.split("-")[-2:])
  except(ValueError,IndexError):continue
  for b in pit.parse_archive(zipfile.read_bytes(),symbol,(y,m)):
   if b["t"] in d:raise RuntimeError(f"Duplicate timestamp for {symbol}")
   d[b["t"]]=b
 return d

def eligible_signals(manifest,loads=cache_daily):
 """Historically admitted watchlist permits later pullbacks off the daily top-ten.
 Every member must trace back to a prior/same-day ORIGINAL leaderboard approval.
 """
 signals=[]
 counts=collections.Counter()
 approved={}
 all_snaps=manifest.get("warmup_snapshots",[])+manifest["snapshots"]
 study_days={x["as_of_utc"] for x in manifest["snapshots"]}
 for snap in all_snaps:
  day=dt.date.fromisoformat(snap["as_of_utc"][:10])-dt.timedelta(days=1)
  is_study=snap["as_of_utc"] in study_days
  for raw in snap["original_market_top10"]:
   if is_study:counts["raw_topten_member_days"]+=1
   checks=raw["leader_gate"]
   if checks["qualified_research_proxy"]:
    approved[(raw["symbol"],str(day))]={"as_of_utc":snap["as_of_utc"],
                                        "rank":raw["rank"],"checks":checks}
    if is_study:counts["three_hard_gates_qualified"]+=1
   elif is_study:counts["failed_hard_gates"]+=1
  if not is_study:continue
  for member in snap.get("watchlist",[]):
   counts["watchlist_member_days"]+=1
   sym=member["symbol"]
   admit=member["admission_day"]
   if dt.date.fromisoformat(admit)>day:
    raise RuntimeError("FUTURE_WATCHLIST_ADMISSION")
   past=approved.get((sym,admit))
   if not past or past["as_of_utc"]!=member["admission_as_of_utc"] or past["rank"]!=member["rank_at_admission"]:
    raise RuntimeError(f"WATCHLIST_MEMBER_HAS_NO_HISTORIC_TOP10_GATE_EVIDENCE {sym} {admit}")
   hard=past["checks"]
   if not all(hard[k] for k in ("hard1_good_daily_structure","hard2_first_wave_volume","hard3_relative_strength","market_spring_summer_proxy")):
    raise RuntimeError(f"WATCHLIST_MEMBER_ADMITTED_WITH_FAILED_HARD_GATE {sym}")
   if not member.get("market_temperature_pass_on_day"):
    counts["off_season_cannot_trade"]+=1;continue
   last90=pit.last_k(loads(sym),day,90)
   if last90 is None:
    counts["watchlist_has_no_current_90day_bars"]+=1;continue
   setups=old.three_setups(last90,len(last90)-1)
   if not setups:
    counts["qualified_without_buy_point"]+=1;continue
   counts["qualified_buy_point_occurrences"]+=len(setups)
   signals.append({"symbol":sym,"day":str(day),
                   "rank":member["rank_at_admission"],
                   "admission_day":admit,"pattern_types":[v[0] for v in setups],
                   "history":last90})
 return signals,counts

def scan_entries(signals):
 candidates=[]
 rejected=collections.Counter()
 absent_months=set()
 for info in signals:
  day=dt.date.fromisoformat(info["day"])+dt.timedelta(days=1)
  s=info["symbol"]
  key=(s,day.year,day.month)
  if key in absent_months:
   rejected["verified_futures_month_absent_cached"]+=1
   continue
  try:
   five,mark=old.intra(s,day)
  except Exception as e:
   if "ARCHIVE_CONFIRMED_ABSENT" in str(e):absent_months.add(key)
   rejected["missing_real_futures_5m_or_mark_archive"]+=1;continue
  turn=old.find_turn(five,mark)
  if not turn:
   rejected["no_five_min_confirmation"]+=1;continue
  # history already ends at signaling daily close. DO NOT pass any candles >= entry day.
  tps=old.targets(info["history"],len(info["history"])-1,turn["entry"],turn["stop"])
  if tps is None:
   rejected["no_two_confirmed_resistances_at_3r"]+=1;continue
  tp1,tp2,r1,r2=tps
  candidate={k:v for k,v in info.items() if k!="history"}
  candidate.update({"entry":turn,"tp1":tp1,"tp2":tp2,"r1":r1,"r2":r2})
  candidates.append(candidate)
 return candidates,rejected

def fill(candidates,period_end):
 """One live position: compare ENTRY TIMES, not arbitrary daily ranking.
    Each candidate's realized PnL may be counted only after its exit;
    risk model retains explicit lack of funding / liquidation assumptions.
 """
 nav=1.0;peak=1.0;worst=0.0;busy_until=-1
 trades=[];rejected=collections.Counter()
 candidates.sort(key=lambda x:(x["entry"]["ts"],x["rank"],x["symbol"]))
 for c in candidates:
  enter=c["entry"]["ts"]
  if enter<busy_until:
   rejected["position_is_open"]+=1;continue
  e=c["entry"];s=c["symbol"]
  leverage=min(.1/(1-e["stop"]/e["entry"]),5.0)
  if leverage<=0 or leverage>5:raise ValueError("invalid leverage")
  try:
   gross,legs,done=old.exit_trade(s,e,e["stop"],c["tp1"],c["tp2"],
                                   dt.datetime.fromtimestamp(enter/1000,dt.timezone.utc).date(),period_end)
  except Exception as ex:
   rejected["incomplete_future_5m_exit_mark_data"]+=1;continue
  if not done:
   rejected["unresolved_position"]+=1;continue
  # Hypothetical 1/3 cash allocated to margin, <=5x alt, roundtrip fee on notional.
  notional=nav/3*leverage
  pnl=notional*(gross-.002)
  start_nav=nav;nav+=pnl
  if nav<=0:raise RuntimeError("hypothetical NAV exhausted; reject further evaluation")
  peak=max(peak,nav);worst=min(worst,nav/peak-1)
  busy_until=legs[-1]["ts"]+300000
  trades.append({"symbol":s,"signal_day":c["day"],"historical_rank":c["rank"],
                 "buy_points":c["pattern_types"],"entry_utc":dt.datetime.fromtimestamp(enter/1000,dt.timezone.utc).isoformat(),
                 "entry_price":e["entry"],"stop":e["stop"],"tp1":c["tp1"],"tp2":c["tp2"],
                 "leverage":round(leverage,3),"nav_before":round(start_nav,6),
                 "nav_after":round(nav,6),"pnl":round(pnl,6),"exit_utc":dt.datetime.fromtimestamp(legs[-1]["ts"]/1000,dt.timezone.utc).isoformat(),"exit_legs":legs})
 return {"completed_trades":len(trades),"return_pct":round((nav-1)*100,3),
         "realized_nav_max_dd_pct":round(worst*100,3),
         "trades":trades,"failures":dict(rejected)}

def main():
 manifest=json.loads((ROOT/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 if manifest["status"]!="HISTORICAL_UNIVERSE_RECONSTRUCTED":raise SystemExit("FAIL CLOSED: PIT universe not verified")
 qualified,stats=eligible_signals(manifest)
 print("PIT_BUY_GATE",dict(stats),"signals",len(qualified),flush=True)
 entries,entry_rejections=scan_entries(qualified)
 print("PIT_5MIN_ENTRIES",len(entries),dict(entry_rejections),flush=True)
 # The research-only 20-day exit is NOT part of original MD; clearly tag separately.
 end=dt.date.fromisoformat(manifest["study_dates"][1])+dt.timedelta(days=20)
 tested=fill(entries,end)
 report={"version":"pit-altcoin-historical-trades-v1",
         "scope":"historically reconstructed all-market daily UTC top10; not exact intraday rolling 24h ticker",
         "status":"RESEARCH_ONLY_NO_LIVE_APPROVAL",
         "data_date_window":manifest["study_dates"],"all_time_historical_symbol_inventory":manifest["observed_historical_symbols_inventory_count"],
         "raw_snapshot_memberships":stats["raw_topten_member_days"],
         "watchlist_member_days":stats["watchlist_member_days"],
         "original_top10_required_on_signal_day":False,
         "counts":dict(stats),"entry_rejections":dict(entry_rejections),
         "conditional_entries":len(entries),"execution":tested,
         "assumptions":{"fee_slippage_roundtrip_bps_on_notional":20,"stop_trigger":"5m futures mark-price low",
                        "entry":"first next-day 5m reversal followed by next 5m open","one_live_trade_only":True,
                        "margin_fraction":1/3,"max_alt_leverage":5,
                        "research_extra_max_holding_days":20},
         "limitations":["Only a 7-day historically correct selection pilot, NOT full 2025-2026 profitability",
                        "BTC regime/three leader gates/three buying points implemented with separately disclosed research proxies",
                        "Funding and liquidation simulation absent; realized NAV max drawdown understates mark-to-market DD",
                        "20-day time exit does not originate in original MD","No exact historical intraday 24h ticker ranking; UTC previous-daily-close to close",
                        "Same-bar stop-first assumption; no trade-level bid-ask spread or queue conditions"]}
 (ROOT/"historical_pit_trades_v1.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
 fields=["symbol","signal_day","historical_rank","buy_points","entry_utc","entry_price","stop","tp1","tp2","leverage","nav_before","nav_after","pnl","exit_utc"]
 with (ROOT/"historical_pit_trades_v1.csv").open("w",encoding="utf8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for t in tested["trades"]:w.writerow({x:json.dumps(t[x],ensure_ascii=False) if x=="buy_points" else t.get(x) for x in fields})
 with (ROOT/"historical_pit_trades_v1.md").open("w",encoding="utf8") as f:
  f.write("# Bit浪浪历史当时选币后的真实K线交易核查\n\n**旧固定16币53笔记录不再作为策略评估样本。**\n\n")
  f.write(f"日期：{manifest['study_dates']}，原始前十币日次数：{stats['raw_topten_member_days']}，三项龙头门槛通过：{stats['three_hard_gates_qualified']}，三类买点出现：{stats['qualified_buy_point_occurrences']}，5分钟+3R进场候选：{len(entries)}，完整交易：{tested['completed_trades']}。\n\n")
  f.write(f"研究性利润：{tested['return_pct']:+.3f}%；已平仓净值回撤：{tested['realized_nav_max_dd_pct']:.3f}%。**小样本绝不能作为收益预测。**\n\n")
  f.write("超时退出20日为新增模拟规则，不在原MD中；完整历史榜单、资金费率、逐5m净值回撤等尚待验证。\n")
 print("HISTORICAL_PIT_TRADE_AUDIT_COMPLETED",tested["completed_trades"],tested["return_pct"],flush=True)
if __name__=="__main__":main()
