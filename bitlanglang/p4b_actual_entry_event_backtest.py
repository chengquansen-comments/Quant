#!/usr/bin/env python3
"""P4b: original-MD faithful event identity, consume ONLY on real simulated entry.

P4a was too strict: consumed an episode on the FIRST daily setup even when
next-day historical 5m confirmation/3R check failed. P4b allows the existing
event to keep waiting until a real 5m+3R entry. Once an entry occurs, the
event ID is consumed: no second entry, regardless of stop/TP. Third+ event
is never eligible. Frozen P2 daily buy1 and buy3 remain intact.

Same Binance historical universe and static capital silo as frozen P2.
All 3%, 2%, 15% are research proxies already present in original code,
NOT claims about original MD numeric thresholds.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,json,pathlib
import historical_pit_continuous_v1 as cont
import historical_pit_trade_v1 as old_trade
import historical_pit_silo_v2 as silo
import p4_historical_event_backtest as p4a
import p4_pullback_events as evt

ROOT=pathlib.Path(__file__).parent

def gate_entries_only(signals,admissions,classifier=evt.classify_daily):
 candidates=[]
 counts=collections.Counter()
 reasons=collections.Counter()
 signal_audit=[]
 per_episode=collections.Counter()
 for raw in sorted(signals,key=lambda z:(z["day"],z["rank"],z["symbol"])):
  counts["P2_existing_daily_signals"]+=1
  original=raw["pattern_types"]
  updated=[x for x in original if x!="BUY2_PULLBACK"]
  diag={"reason":"no_buy2"}
  episode=None;eid=None
  if "BUY2_PULLBACK" in original:
   counts["P2_existing_buy2_daily_signals"]+=1
   evidence=admissions.get((raw["symbol"],raw["admission_day"]))
   if not evidence or evidence["rank"]!=raw["rank"]:
    raise RuntimeError("P4b_POINT_IN_TIME_ADMISSION_OR_RANK_MISMATCH")
   episode,diag=classifier(raw["symbol"],raw["admission_day"],
                                    evidence["breakout_day"],raw["history"],raw["day"])
   if episode is not None: eid=episode.event_id
   if diag["reason"]=="ready" and episode and episode.episode_number<=2:
    updated.append("BUY2_PULLBACK")
    counts["P4b_eligible_buy2_daily_candidates"]+=1
    per_episode[eid]+=1
   else:
    reasons[diag["reason"]]+=1
    counts["P4b_invalid_buy2_daily_candidates"]+=1
  if updated:
   item={**raw,"pattern_types":updated}
   if "BUY2_PULLBACK" in updated:
    item.update({"pullback_event_id":eid,
                 "pullback_episode_number":episode.episode_number,
                 "pullback_start_day":episode.start_day,
                 "pullback_breakout_day":evidence["breakout_day"]})
   candidates.append(item)
   counts["P4b_prescreen_signal_days"]+=1
  else:counts["P4b_fully_removed_signal_days"]+=1
  if "BUY2_PULLBACK" in original:
   signal_audit.append({"symbol":raw["symbol"],"admission_day":raw["admission_day"],
                       "signal_day":raw["day"],"event_id":eid,
                       "episode_number":episode.episode_number if episode else None,
                       "reason":diag["reason"],"buy2_daily_eligible":"BUY2_PULLBACK" in updated,
                       "retains_other_buy_points":bool(len(updated)>int("BUY2_PULLBACK" in updated))})
 counts["P4b_distinct_eligible_event_ids"]=len(per_episode)
 counts["P4b_eligible_repeated_daily_signals"]=sum(v-1 for v in per_episode.values())
 if counts["P4b_prescreen_signal_days"]>counts["P2_existing_daily_signals"]:
  raise RuntimeError("P4b_CREATED_NEW_ENTRY_DAYS")
 return candidates,counts,reasons,signal_audit

def replay(manifest,p2,p4a_report=None,classifier=evt.classify_daily):
 if manifest.get("status")!="HISTORICAL_UNIVERSE_RECONSTRUCTED":
  raise RuntimeError("FROZEN_PIT_MARKET_NOT_APPROVED")
 start,end=cont.schedule(manifest)
 if start!=dt.date(2023,1,1) or end!=dt.date(2026,9,30):
  raise RuntimeError("P4b_FROZEN_STUDY_WINDOW_MISMATCH")
 if p2["execution"]["closed_trades"]!=92 or abs(p2["execution"]["return_pct"]-62.0086)>1e-4:
  raise RuntimeError("P4b_UNEXPECTED_P2_CHAMPION")
 cache=functools.lru_cache(maxsize=256)(old_trade.cache_daily)
 if len(cache("BTCUSDT"))<1300 or len(cache("TWTUSDT"))<200:
  raise RuntimeError("P4b_INCOMPLETE_OFFICIAL_SPOT_KLINE_CACHE")
 frozen_signals,selection_counts=old_trade.eligible_signals(manifest,loads=cache)
 if len(frozen_signals)<92:raise RuntimeError("P4b_HISTORIC_BUY_SIGNALS_INSUFFICIENT")
 raw,counts,reasons,audit=gate_entries_only(frozen_signals,p4a.historical_evidence(manifest),classifier=classifier)
 print("P4b_WAIT_FOR_CONFIRMED_EXECUTION",dict(counts),"reasons",dict(reasons),flush=True)
 entries,rejected=old_trade.scan_entries(raw)
 print("P4b_FUTURES_5M_CONFIRMATIONS",len(entries),dict(rejected),flush=True)
 if len(entries)>counts["P4b_prescreen_signal_days"]:
  raise RuntimeError("P4b_GENERATED_EXTRA_FUTURES_TRADES")
 sim=silo.simulate(entries,start,end,unique_event_on_execution=True)
 if sim["summary"]["total_days"]!=1369:raise RuntimeError("P4b_NONCONTIGUOUS_ACCOUNT")
 if sim["summary"].get("unique_pullback_events_actually_opened",0)>counts["P4b_distinct_eligible_event_ids"]:
  raise RuntimeError("P4b_MORE_EXECUTIONS_THAN_EVENTS")
 backrefs={}
 for c in entries:
  t=dt.datetime.fromtimestamp(c["entry"]["ts"]/1000,dt.timezone.utc).isoformat()
  key=(c["symbol"],t)
  if key in backrefs:raise RuntimeError("P4b_DUPLICATE_INTRADAY_TIME")
  backrefs[key]=c
 closed=[];seen=set()
 for t in sim["trades"]:
  key=(t["symbol"],t["entry_utc"])
  c=backrefs.get(key)
  if not c:raise RuntimeError("P4b_ORPHAN_EXECUTION")
  event_id=t.get("pullback_event_id")
  if event_id:
   if event_id in seen:raise RuntimeError("P4b_DOUBLE_EXECUTED_BUY2_EVENT")
   seen.add(event_id)
  closed.append({"symbol":t["symbol"],"admission_day":t["admission_day"],
                 "signal_day":t["historical_signal_day"],"entry_utc":t["entry_utc"],
                 "exit_utc":t["exit_utc"],"buy_points":c["pattern_types"],
                 "pullback_event_id":event_id,"episode":t.get("pullback_episode_number"),
                 "net_pnl":t["trade_net_pnl"],"wallet_total_after":t["total_wealth_after"]})
 baseline=p2["execution"]
 s=sim["summary"]
 out={"version":"P4b-PIT-actual-entry-event-lock-v1",
      "status":"RESEARCH_ONLY_NO_TRADING_APPROVAL",
      "source":{"frozen_P2_run":38317241605,"P4a_first_signal_lock_run":38320079760,
                "date_range":[str(start),str(end)]},
      "baseline":{"closed_trades":baseline["closed_trades"],
                  "return_pct":baseline["return_pct"],
                  "daily_dd_pct":baseline["total_max_dd_daily_pct"],
                  "marklow_dd_pct":baseline["observed_5m_mark_low_max_dd_pct"],
                  "wealth_end":baseline["final_total_wealth"]},
      "P4a_control":p4a_report and
                    {"closed_trades":p4a_report["new_execution"]["closed_trades"],
                     "return_pct":p4a_report["new_execution"]["return_pct"],
                     "daily_dd_pct":p4a_report["new_execution"]["total_max_dd_daily_pct"],
                     "marklow_dd_pct":p4a_report["new_execution"]["observed_5m_mark_low_max_dd_pct"]},
      "comparison":{"P2_vs_P4b_return_change_pct_pts":round(s["return_pct"]-baseline["return_pct"],4),
                    "P2_vs_P4b_daily_dd_change_pct_pts":round(s["total_max_dd_daily_pct"]-baseline["total_max_dd_daily_pct"],4)},
      "event_gate_counts":dict(counts),"event_gate_reject_reasons":dict(reasons),
      "intraday_gate_rejects":dict(rejected),"intraday_confirmations":len(entries),
      "P4b_execution":s,
      "annual_account":p4a.year_nav(sim["daily_nav"]),
      "account_wallet_transactions":len(sim["wallet_transfers"]),
      "event_signal_diagnostic":audit,"new_trades":closed,"new_daily_nav":sim["daily_nav"],
      "limitations":["Numeric 3%,2%,15% episode rules are P2 research proxies, not explicitly fixed by original MD",
                     "Buy2 is P2's existing daily pattern subset; original trend-upturn proxy remains",
                     "Episode ID locks on first ACTUAL simulated trade, NOT first daily candidate (repaired from P4a)",
                     "Same source historical 2023-2026 already inspected: not an unseen out-of-sample sample",
                     "All historical candidate names and daily leaderboard proxies still as frozen P2",
                     "Missing funding, clearing/liquidation orderbook execution, precise intraday rolling24h ticker",
                     "No tuning/selecting P4b just because it would maximize ROI from the same known sample"]}
 return out

def save(output,root):
 root.mkdir(parents=True,exist_ok=True)
 clean={k:v for k,v in output.items() if k not in ("event_signal_diagnostic","new_trades","new_daily_nav")}
 (root/"p4b_event_entry_report.json").write_text(json.dumps(clean,ensure_ascii=False,indent=2),encoding="utf8")
 for filename,data,keys in [
  ("p4b_event_eligibility.csv",output["event_signal_diagnostic"],
   ["symbol","admission_day","signal_day","event_id","episode_number","reason","buy2_daily_eligible","retains_other_buy_points"]),
  ("p4b_trades.csv",output["new_trades"],
   ["symbol","admission_day","signal_day","entry_utc","exit_utc","buy_points","pullback_event_id","episode","net_pnl","wallet_total_after"]),
  ("p4b_daily_nav.csv",output["new_daily_nav"],["utc_date","total_nav","dd_pct"])]:
  with (root/filename).open("w",encoding="utf8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
   for row in data:w.writerow({k:json.dumps(row[k],ensure_ascii=False) if k=="buy_points" and k in row else row.get(k) for k in keys})
 b=output["baseline"];a=output["P4a_control"];e=output["P4b_execution"];c=output["event_gate_counts"]
 lines=["# Bit浪浪P4b｜小分歧只在实际开仓后锁定事件（1369天配对回测）","",
        "**P4a存在日线候选即过早消费资格的实现偏差；P4b依据5分钟确认和3R审核后的实际模拟开仓才消费。**",
        "两者与P2都使用同一历史币池、BTC市场闸门、入场/离场规则、固定三分仓资金；P4a与P4b均非原MD主观形态的完整客观还原。",
        "",
        "| 策略 | P2原基线 | P4a 日线信号即锁定 | P4b 实际开仓才锁定 |",
        "|---|---:|---:|---:|",
        f"| 成交笔数 | {b['closed_trades']} | {a['closed_trades'] if a else '—'} | {e['closed_trades']} |",
        f"| 累计净收益 | {b['return_pct']:+.3f}% | {a['return_pct']:+.3f}%"+" | "+f"{e['return_pct']:+.3f}% |" if a else f"| 累计净收益 | {b['return_pct']:+.3f}% | — | {e['return_pct']:+.3f}% |",
        f"| 逐日账户最大回撤 | {b['daily_dd_pct']:.3f}% | {a['daily_dd_pct']:.3f}%"+" | "+f"{e['total_max_dd_daily_pct']:.3f}% |" if a else f"| 逐日账户最大回撤 | {b['daily_dd_pct']:.3f}% | — | {e['total_max_dd_daily_pct']:.3f}% |",
        f"| 5m Mark最低点估算回撤 | {b['marklow_dd_pct']:.3f}% | {a['marklow_dd_pct']:.3f}%"+" | "+f"{e['observed_5m_mark_low_max_dd_pct']:.3f}% |" if a else f"| 5m Mark最低点估算回撤 | {b['marklow_dd_pct']:.3f}% | — | {e['observed_5m_mark_low_max_dd_pct']:.3f}% |",
        "",
        "## 买点信号链条","",
        f"- P2原买点二符合日报门槛 {c['P2_existing_buy2_daily_signals']} 币日。",
        f"- P4b在历史回调事件1、2且日线未失效的币日 {c['P4b_eligible_buy2_daily_candidates']}，独立事件 {c['P4b_distinct_eligible_event_ids']}。",
        f"- 有效事件中，不同日期对同一事件的后续候选信号 {c['P4b_eligible_repeated_daily_signals']} 次，**必须等待有效5m入场，之前不占用事件名额**。",
        f"- 最终实际成功开仓的唯一买点二事件 {e['unique_pullback_events_actually_opened']} 个；不可能同事件两次开仓。",
        "",
        "## 逐年账户净收益与年内回撤","",
        "| 年份 | 账户收益 | 年内回撤 |","|---|---:|---:|"]
 for year,value in output["annual_account"].items():
  lines.append(f"| {year} | {value['year_return_pct']:+.3f}% | {value['year_max_drawdown_pct']:.3f}% |")
 lines+=["","## 本轮结论与局限","",
         "- 事件锁定由P4a的**第一次日线候选信号**改成P4b的**已经通过合约5分钟、目标3R、资金检查的模拟实际开仓**。这纠正了可能误删合法买点的偏差。",
         "- 无新的盈利最优化阈值：3%/2%/15%沿用原P2研究代理，原MD仅明确第一次/第二次，第三次禁止。",
         "- P4b相对P2仅为研究性实现保真对照，不构成新的可交易Alpha证明。",
         "- 资金费率、合约历史存续与强平、实际滑点/冲击、真实滚动24小时榜单依然缺失，且2026已看过不算真实新样本外。"]
 (root/"p4b_event_entry_report.md").write_text("\n".join(lines)+"\n",encoding="utf8")
 print("P4b_EXECUTED_EVENT_REPLAY_ACCEPTED",e["total_days"],e["closed_trades"],e["return_pct"],
       "event_entries",e["unique_pullback_events_actually_opened"],flush=True)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--baseline",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--p4a",type=pathlib.Path,default=None)
 ap.add_argument("--output",type=pathlib.Path,default=ROOT)
 args=ap.parse_args()
 manifest=json.loads((args.baseline/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 p2=json.loads((args.baseline/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 x=json.loads((args.p4a/"p4_event_comparison.json").read_text(encoding="utf8")) if args.p4a else None
 save(replay(manifest,p2,x),args.output)
if __name__=="__main__":main()
