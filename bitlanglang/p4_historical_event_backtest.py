#!/usr/bin/env python3
"""P4 one-shot event-identity counterfactual over FROZEN full historical PIT universe.

Inputs: data/p2/historical_pit_universe_v1.json from successful P2 run 38317241605
and data/p2/historical_pit_silo_v2.json. Exactly the original P2 daily top10,
mandatory 3 leader gates, persistent historical <=8-watchlist, fixed capital
silo, dynamic leverage and two resistance targets. ONLY replace old BUY2 with
a subset requiring historical fixed episode IDs and <=2 episodes.

This is a controlled engineering-fidelity intervention, not parameter tuning.
No look-ahead: each day classifies ONLY first 90 closed daily OHLCV bars.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,json,pathlib
import historical_pit_continuous_v1 as cont
import historical_pit_trade_v1 as old_trade
import historical_pit_silo_v2 as silo
import p4_pullback_events as evt
ROOT=pathlib.Path(__file__).parent

def historical_evidence(manifest):
 """Freeze originally admitted launch dates from original full-market leaderboard."""
 table={}
 snaps=manifest.get("warmup_snapshots",[])+manifest["snapshots"]
 for snap in snaps:
  day=(dt.date.fromisoformat(snap["as_of_utc"][:10])-dt.timedelta(days=1)).isoformat()
  for coin in snap["original_market_top10"]:
   g=coin["leader_gate"]
   if not g.get("qualified_research_proxy"):continue
   bx=g.get("hard1_box_evidence")
   if not bx or not bx.get("breakout_day_utc"):
    raise RuntimeError(f"QUALIFIED_HISTORIC_LEADER_MISSING_LAUNCH_ANCHOR {coin['symbol']} {day}")
   key=(coin["symbol"],day)
   if key in table:raise RuntimeError("DUPLICATED_HISTORICAL_ADMISSION")
   table[key]={"breakout_day":bx["breakout_day_utc"],
               "rank":coin["rank"],"gate_provenance":snap["as_of_utc"]}
 return table

def gate_existing_p2_signals(signals,original_evidence):
 """Preserve BUY1/BUY3; P4 BUY2 is STRICT SUBSET of P2 BUY2 daily signals."""
 result=[]
 consumed=set()
 counts=collections.Counter()
 reasons=collections.Counter()
 provenance=[]
 for s in sorted(signals,key=lambda x:(x["day"],x["rank"],x["symbol"])):
  labels=s["pattern_types"]
  if not isinstance(labels,list) or not labels:raise RuntimeError("BAD_BASELINE_DAILY_LABELS")
  counts["baseline_signal_days"]+=1
  new=[label for label in labels if label!="BUY2_PULLBACK"]
  rejected=None
  event_data=None
  if "BUY2_PULLBACK" in labels:
   counts["baseline_buy2_daily_signal_days"]+=1
   key=(s["symbol"],s["admission_day"])
   ev=original_evidence.get(key)
   if ev is None or ev["rank"]!=s["rank"]:
    raise RuntimeError(f"NO_POINT_IN_TIME_ADMISSION {key}")
   if ev["breakout_day"]>s["admission_day"]:
    raise RuntimeError(f"FUTURE_LAUNCH_ANCHOR {key}")
   event,diag=evt.classify_daily(s["symbol"],s["admission_day"],ev["breakout_day"],s["history"],s["day"])
   ok,reason=evt.verify_signal(event,diag,s["admission_day"],s["day"],consumed)
   event_data={"id":event.event_id if event else None,
               "episode_number":event.episode_number if event else None,
               "episode_start":event.start_day if event else None,
               "anchor_breakout_day":ev["breakout_day"],
               "signal_day":s["day"],"reason":reason}
   reasons[reason]+=1
   if ok:
    counts["event_unique_accepted_buy2_signal_days"]+=1
    new.append("BUY2_PULLBACK")
   else:
    counts["event_rejected_buy2_signal_days"]+=1
    rejected=reason
  if not new:
   counts["fully_removed_daily_signal_days"]+=1
  else:
   counts["p4_signal_days"]+=1
   rec={**s,"pattern_types":new}
   if "BUY2_PULLBACK" in new:
    rec["pullback_event_id"]=event_data["id"]
    rec["pullback_episode_number"]=event_data["episode_number"]
    rec["pullback_start_day"]=event_data["episode_start"]
    rec["pullback_breakout_day"]=event_data["anchor_breakout_day"]
   result.append(rec)
  if "BUY2_PULLBACK" in labels:
   provenance.append({"symbol":s["symbol"],"admission_day":s["admission_day"],
                      "signal_day":s["day"],"rank":s["rank"],
                      "had_other_pattern":len(labels)>1,
                      "p4_buy2_pass":rejected is None,
                      **event_data})
 if len(consumed)!=counts["event_unique_accepted_buy2_signal_days"]:
  raise RuntimeError("EVENT_ID_WAS_REUSED")
 if counts["event_unique_accepted_buy2_signal_days"]+counts["event_rejected_buy2_signal_days"]!=counts["baseline_buy2_daily_signal_days"]:
  raise RuntimeError("BASELINE_BUY2_COUNT_NOT_RECONCILED")
 if counts["p4_signal_days"]>counts["baseline_signal_days"]:
  raise RuntimeError("P4_CREATED_NEW_DAILY_SIGNAL")
 return result,counts,reasons,provenance

def year_nav(daily):
 results={};prior=1.
 for year in sorted({x["utc_date"][:4] for x in daily}):
  v=[x for x in daily if x["utc_date"].startswith(year)]
  end=v[-1]["total_nav"]
  peak=prior;dd=0.
  for x in v:
   nav=x["total_nav"];peak=max(peak,nav);dd=min(dd,nav/peak-1)
  results[year]={"year_return_pct":round((end/prior-1)*100,4),
                 "year_max_drawdown_pct":round(dd*100,4),
                 "end_wealth":round(end,9)}
  prior=end
 return results

def execute(manifest,baseline):
 if manifest.get("status")!="HISTORICAL_UNIVERSE_RECONSTRUCTED":
  raise RuntimeError("FROZEN_PIT_UNIVERSE_NOT_VERIFIED")
 start,end=cont.schedule(manifest)
 if start!=dt.date(2023,1,1) or end!=dt.date(2026,9,30):
  raise RuntimeError("FROZEN_COMPARISON_MUST_MATCH_1369_DAY_BASELINE")
 if baseline["execution"]["closed_trades"]!=92 or abs(baseline["execution"]["return_pct"]-62.0086)>1e-4:
  raise RuntimeError("P2_BENCHMARK_UNEXPECTED_OR_NOT_FROZEN")
 loader=functools.lru_cache(maxsize=256)(old_trade.cache_daily)
 if len(loader("BTCUSDT"))<1300 or len(loader("TWTUSDT"))<200:
  raise RuntimeError("P4_FAIL_CLOSED: OFFICIAL_SPOT_MONTHLY_CACHE_MISSING; DO_NOT_TREAT_AS_ZERO_SIGNAL")
 p2signals,selection_counts=old_trade.eligible_signals(manifest,loads=loader)
 if len(p2signals)<92:raise RuntimeError("P2_DAILY_SIGNALS_UNEXPECTEDLY_EMPTY")
 p4signals,counts,reasons,events=gate_existing_p2_signals(p2signals,historical_evidence(manifest))
 print("P4_EVENT_GATE",dict(counts),"reasons",dict(reasons),flush=True)
 entries,entry_failures=old_trade.scan_entries(p4signals)
 print("P4_REAL_FUTURES_5M_ENTRIES",len(entries),dict(entry_failures),flush=True)
 if len(entries)>counts["p4_signal_days"]:
  raise RuntimeError("P4_INTRADAY_GATE_GENERATED_EXTRA_ENTRIES")
 sim=silo.simulate(entries,start,end)
 stats=sim["summary"]
 if stats["total_days"]!=1369:
  raise RuntimeError("P4_ACCOUNT_DID_NOT_RUN_ALL_1369_DAYS")
 trade_index={}
 for ent in entries:
  ts=dt.datetime.fromtimestamp(ent["entry"]["ts"]/1000,dt.timezone.utc).isoformat()
  key=(ent["symbol"],ts)
  if key in trade_index:raise RuntimeError("P4_DUPLICATED_INTRADAY_ENTRY")
  trade_index[key]=ent
 completed=[]
 paid_events=set()
 for row in sim["trades"]:
  key=(row["symbol"],row["entry_utc"])
  c=trade_index.get(key)
  if c is None:raise RuntimeError(f"P4_EXECUTED_UNKNOWN_ENTRY {key}")
  eid=c.get("pullback_event_id")
  if eid:
   if eid in paid_events:raise RuntimeError(f"P4_DUPLICATE_EXECUTED_EVENT {eid}")
   paid_events.add(eid)
  completed.append({"symbol":row["symbol"],"admission_day":row["admission_day"],
                    "signal_day":row["historical_signal_day"],
                    "entry_utc":row["entry_utc"],"exit_utc":row["exit_utc"],
                    "buy_points":c["pattern_types"],
                    "pullback_event_id":eid,
                    "episode_number":c.get("pullback_episode_number"),
                    "pullback_start":c.get("pullback_start_day"),
                    "pnl":row["trade_net_pnl"],
                    "total_wealth_after":row["total_wealth_after"]})
 baseline_end=baseline["execution"]["final_total_wealth"]
 delta=stats["final_total_wealth"]-baseline_end
 return {"version":"P4-same-event-id-counterfactual-v1",
         "status":"RESEARCH_ONLY_RULE_FIDELITY_NO_PRODUCTION_APPROVAL",
         "source":{"P2_pinned_run_id":38317241605,"study_dates":manifest["study_dates"],
                   "baseline_trades":baseline["execution"]["closed_trades"],
                   "baseline_return_pct":baseline["execution"]["return_pct"],
                   "baseline_daily_max_drawdown_pct":baseline["execution"]["total_max_dd_daily_pct"],
                   "baseline_marklow_max_drawdown_pct":baseline["execution"]["observed_5m_mark_low_max_dd_pct"]},
         "change_scope":"Only BUY2: one candidate per historical event ID, max two episodes since admission breakout. BUY1/BUY3 untouched. No strategy threshold optimization.",
         "assumptions":{"pullback_start_dd_pct":evt.START_DRAWDOWN*100,
                        "pullback_end_recovery_to_peak_pct":(1-evt.RECOVERY_DISTANCE)*100,
                        "signal_max_dd_pct":evt.MAX_SIGNAL_DRAWDOWN*100,
                        "all_new_numerical_parameters_from_MD":False,
                        "P4_buy2_subset_of_P2_buy2":True,"unchanged_one_third_isolated_silo":True,
                        "unchanged_mark_stop_dynamic_leverage_and_fees":True,
                        "funding_and_liquidation_modeled":False},
         "admission_selection_counts":dict(selection_counts),
         "event_gate_counts":dict(counts),"event_rejection_reasons":dict(reasons),
         "five_minute_entry_failures":dict(entry_failures),
         "conditional_5m_entries":len(entries),
         "new_execution":stats,
         "absolute_return_change_percentage_points":round(stats["return_pct"]-baseline["execution"]["return_pct"],4),
         "terminal_wealth_change_vs_P2":round(delta,9),
         "year_nav_event_gate":year_nav(sim["daily_nav"]),
         "limitations":["The original human small-pullback definition is not uniquely machine executable; this uses P2 preexisting 3%,2%,15% proxies.",
                        "Daily close-based episodes may conflate 5m intraday pullbacks; not proven trader-equivalent",
                        "All 2023-2026 historical outcomes have been viewed; this is an implementation audit NOT out-of-sample evidence",
                        "No funding, liquidation, realistic orderbook slippage and live 24h Binance ticker snapshots",
                        "A no-entry outcome after duplicate suppression does not prove alpha, and may remove profitable re-entries",
                        "Historical top10 and 3 leader rules remain their frozen research proxies",
                        "Original P2 and P4 have different trade sequences; results are full re-simulations, NOT subtractions of historic P2 P&L."],
         "closed_trades":completed,"event_audit":events,"daily_nav":sim["daily_nav"],
         "wallet_transfers":sim["wallet_transfers"],"open_position":sim["open_position"]}

def render(result,destination):
 destination.mkdir(parents=True,exist_ok=True)
 for fname,arr,columns in [
  ("p4_event_signal_audit.csv",result["event_audit"],["symbol","admission_day","signal_day","rank","had_other_pattern","p4_buy2_pass","id","episode_number","episode_start","anchor_breakout_day","reason"]),
  ("p4_event_trades.csv",result["closed_trades"],["symbol","admission_day","signal_day","entry_utc","exit_utc","buy_points","pullback_event_id","episode_number","pullback_start","pnl","total_wealth_after"]),
  ("p4_daily_nav.csv",result["daily_nav"],["utc_date","total_nav","dd_pct"])
 ]:
  with (destination/fname).open("w",encoding="utf-8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
   for row in arr:
    w.writerow({key:json.dumps(row[key],ensure_ascii=False) if key=="buy_points" and key in row else row.get(key) for key in columns})
 clean={k:v for k,v in result.items() if k not in ("event_audit","closed_trades","daily_nav","wallet_transfers")}
 (destination/"p4_event_comparison.json").write_text(json.dumps(clean,ensure_ascii=False,indent=2),encoding="utf-8")
 s=result["new_execution"];b=result["source"];c=result["event_gate_counts"]
 lines=["# Bit浪浪 P4｜首次/第二次小分歧事件状态机：历史配对复核","",
        "**仅纠正事件识别；不修改原MD仓位、杠杆、止损止盈和选币，不批准实盘。**",
        "2023-01-01—2026-09-30 同一历史涨幅榜、相同完整1369天和固定三分仓账户。原始P2所有三类买点按原样输入；本轮只给买点二叠加回调事件ID和首次/第二次限制。",
        "",
        "| 项目 | 冻结P2基线 | P4事件唯一版 |","|---|---:|---:|",
        f"| 完成交易 | {b['baseline_trades']} | {s['closed_trades']} |",
        f"| 全期收益 | {b['baseline_return_pct']:+.4f}% | {s['return_pct']:+.4f}% |",
        f"| 日线净值最大回撤 | {b['baseline_daily_max_drawdown_pct']:.4f}% | {s['total_max_dd_daily_pct']:.4f}% |",
        f"| 已观察5m Mark低点回撤估算 | {b['baseline_marklow_max_drawdown_pct']:.4f}% | {s['observed_5m_mark_low_max_dd_pct']:.4f}% |",
        f"| 期末总权益 | {1+b['baseline_return_pct']/100:.6f} | {s['final_total_wealth']:.6f} |",
        "",
        "## 前置日报信号归因（不是最终成交数）","",
        f"- 旧买点二每日信号：{c.get('baseline_buy2_daily_signal_days',0)}",
        f"- 历史唯一事件买点二通过：{c.get('event_unique_accepted_buy2_signal_days',0)}",
        f"- 历史唯一事件买点二否决：{c.get('event_rejected_buy2_signal_days',0)}",
        f"- 全部三买点信号日旧/新：{c.get('baseline_signal_days',0)}/{c.get('p4_signal_days',0)}",
        "- 买点一、买点三完全保留；一个信号同时含买点一与二时，事件二被否决仍保留买点一。",
        "",
        "## 每年连续账户表现","",
        "| 年份 | P4年度收益 | P4年度内回撤 |","|---|---:|---:|"]
 for year,v in result["year_nav_event_gate"].items():
  lines.append(f"| {year} | {v['year_return_pct']:+.3f}% | {v['year_max_drawdown_pct']:.3f}% |")
 lines+=["","## 防前视与研究边界","",
         "- 事件从当时已确认日线箱体突破日开始编号，只有历史时点上已经收盘的日K可参与。",
         "- 采用P2预先固定的3%回调识别、恢复至前峰值98%视为该事件结束、最大15%作为小分歧研究范围；**原MD没有规定这些百分比**。",
         "- 同一事件ID最多发出一次买点二信号；第三次或以后回调禁止买点二。",
         "- 发出一次日线候选后即消耗事件资格，不因5分钟未成交而在同一事件重新尝试。这是**保守工程限制**，不是原文逐字规则。",
         "- 不触碰原有5分钟入场、Mark止损、两档历史阻力目标、3R审核、固定三分仓资金隔离。",
         "- 不带资金费率/强平/盘口，2026已被研究过；观察到收益改善也不能作为样本外Alpha。",
         "",
         "**结论：这是规则保真性测试，交易削减不必然等于盈利能力提高；需要继续逐笔验证真实小分歧事件。**"]
 (destination/"p4_event_comparison.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
 print("P4_EVENT_COMPARISON_ACCEPTED",s["total_days"],s["closed_trades"],s["return_pct"],
       "unique_daily_events",c["event_unique_accepted_buy2_signal_days"],flush=True)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--baseline",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--output",type=pathlib.Path,default=ROOT)
 args=ap.parse_args()
 manifest=json.loads((args.baseline/"historical_pit_universe_v1.json").read_text(encoding="utf-8"))
 p2=json.loads((args.baseline/"historical_pit_silo_v2.json").read_text(encoding="utf-8"))
 render(execute(manifest,p2),args.output)
if __name__=="__main__":main()
