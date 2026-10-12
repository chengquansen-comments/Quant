#!/usr/bin/env python3
"""P5 frozen P2/P4b 1369-day paired historical altcoin wave-semantic test.

Only redefines episode boundary: a partial bounce to 98% of the old peak
does not reset the episode. A structurally new advance is two CLOSED daily
closes above the previous frozen high. Deep >15% retreat invalidates that
wave's small-pullback BUY2; requires new historically screened launch.
P2 leader admission, buy1/buy3, 5m/3R execution, P2 one-third fixed
collateral and mark stops are copied UNCHANGED.

No search over thresholds and no early observation-based champion promotion.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,functools,json,math,pathlib,statistics
import historical_pit_trade_v1 as bt
import p4b_actual_entry_event_backtest as p4b
import p4_historical_event_backtest as p4a
import p4_pullback_events as old
import p5_wave_structure as stage

def P2_rows(root):
 with (root/"historical_pit_silo_v2_trades.csv").open("r",encoding="utf8",newline="") as f:
  return list(csv.DictReader(f))

def case_audit(p2dir,manifest,p5,result_dir):
 cases=("ALPINEUSDT","TWTUSDT","ZECUSDT","SPKUSDT","CTSIUSDT","SUPERUSDT")
 orig=P2_rows(p2dir)
 evidence=p4a.historical_evidence(manifest)
 selected=[r for r in orig if r["symbol"] in cases]
 if len(selected)<15:raise RuntimeError("P5_FROZEN_LOSS_WINNER_CASES_MISSING")
 candidate={(t["symbol"],t["entry_utc"]):t for t in p5["new_trades"]}
 frozen_p4b={} # historical P4b trades are provided in workflow side-by-side
 import functools
 load=functools.lru_cache(maxsize=256)(bt.cache_daily)
 history_audit=[]
 per_admission=[]
 for symbol in cases:
  rows=[x for x in selected if x["symbol"]==symbol]
  for admission in sorted(set(r["admission_day"] for r in rows)):
   key=(symbol,admission);evidence_row=evidence.get(key)
   if not evidence_row:raise RuntimeError(f"P5_LOST_HISTORICAL_ADMISSION_{key}")
   begin=dt.date.fromisoformat(evidence_row["breakout_day"])
   signals=sorted([r for r in rows if r["admission_day"]==admission],key=lambda t:t["historical_signal_day"])
   last=dt.date.fromisoformat(signals[-1]["historical_signal_day"])
   if (last-begin).days>85:raise RuntimeError("P5_CASE_ANCHOR_90DAY_WINDOW_MISSING")
   spots=load(symbol);btcs=load("BTCUSDT")
   trade_days={r["historical_signal_day"]:[] for r in signals}
   for r in signals:trade_days[r["historical_signal_day"]].append(r)
   q=begin
   rows_n=0
   while q<=last:
    day=q.isoformat()
    seq=[]
    for i in range(89,-1,-1):
     bar=spots.get(bt.pit.dayts(q)-86400000*i)
     if bar is None:break
     seq.append(bar)
    if len(seq)<90:
     raise RuntimeError(f"P5_CASE_MISSING_90DAY_OHLC {symbol} {day}")
    candle=seq[-1]
    if q<dt.date.fromisoformat(admission):
     # The original eventual admission is only a retrospective case locator.
     # Before historical admission, do NOT classify the leader as selectable.
     p4_ev,p4_why=None,{"reason":"before_historical_leader_admission"}
     p5_ev,p5_why=None,{"reason":"before_historical_leader_admission"}
    else:
     p4_ev,p4_why=old.classify_daily(symbol,admission,evidence_row["breakout_day"],seq,day)
     p5_ev,p5_why=stage.classify_daily(symbol,admission,evidence_row["breakout_day"],seq,day)
    vol_prev=sum(b["v"] for b in seq[-8:-1])/7
    btc=btcs.get(bt.pit.dayts(q))
    if not btc:raise RuntimeError(f"P5_BTC_MISSING_CASE {symbol} {day}")
    active_orders=trade_days.get(day,[])
    history_audit.append({"symbol":symbol,"historical_admission_day":admission,
        "historical_breakout_day":str(begin),"utc_day":day,
        "spot_close":round(candle["c"],10),"spot_high":round(candle["h"],10),
        "spot_low":round(candle["l"],10),"spot_volume":round(candle["v"],4),
        "volume_vs_previous_7d_avg":round(candle["v"]/vol_prev,4) if vol_prev>0 else None,
        "btc_daily_close":round(btc["c"],4),
        "P4b_episode":p4_ev.episode_number if p4_ev else None,
        "P4b_reason":p4_why["reason"],
        "P5_episode":p5_ev.episode_number if p5_ev else None,
        "P5_reason":p5_why["reason"],
        "P5_event_id":p5_ev.event_id if p5_ev else None,
        "P2_executed_next_5m":bool(active_orders),
        "P2_execution_pnl":round(sum(float(x["trade_net_pnl"]) for x in active_orders),9),
        "P2_executed_entries":len(active_orders)})
    rows_n+=1;q+=dt.timedelta(days=1)
   outcomes=[]
   for r in signals:
    trade_key=(symbol,r["entry_utc"])
    new=candidate.get(trade_key)
    signal_day=r["historical_signal_day"]
    seq=[v for v in history_audit if v["symbol"]==symbol and v["historical_admission_day"]==admission and v["utc_day"]==signal_day]
    if len(seq)!=1:raise RuntimeError("P5_CASE_SIGNAL_DATE_NOT_ACCOUNTED_FOR")
    d=seq[0]
    outcomes.append({"signal_day":signal_day,"original_P2_entry":r["entry_utc"],
                     "P2_pnl":float(r["trade_net_pnl"]),
                     "P4b_episode":d["P4b_episode"],"P4b_reason":d["P4b_reason"],
                     "P5_episode":d["P5_episode"],"P5_reason":d["P5_reason"],
                     "P5_same_entry_executed":new is not None,
                     "P5_same_entry_pnl":new["net_pnl"] if new else None})
   per_admission.append({"symbol":symbol,"admission_day":admission,
                         "breakout_day":str(begin),"rank_at_admission":evidence_row["rank"],
                         "bars_audited_to_last_signal":rows_n,"P2_original_trades":len(signals),
                         "P2_sum_net_pnl":round(sum(float(x["trade_net_pnl"]) for x in signals),8),
                         "P2_signal_day_outcomes":outcomes})
 return history_audit,per_admission

def generate(manifest,p2,p4b_report,p2dir,out):
 if p4b_report.get("P4b_execution",{}).get("closed_trades")!=48:
  raise RuntimeError("P5_COMPARE_P4b_RUN_IS_NOT_FROZEN_48")
 full=p4b.replay(manifest,p2,classifier=stage.classify_daily)
 s=full["P4b_execution"]
 if s["total_days"]!=1369:raise RuntimeError("P5_MISSING_FULL_HISTORICAL_PERIOD")
 d,cases=case_audit(p2dir,manifest,full,out)
 final={
   "version":"P5-semantic-wave-impulse-v1",
   "status":"RESEARCH_ONLY_SEMANTIC_FIDELITY_NO_PROMOTION",
   "control_runs":{"P2_original":38317241605,"P4b_executed_lock":38320816978},
   "frozen_history":manifest["study_dates"],
   "main_difference":"Separate main uptrend impulses only after two consecutive fully closed daily bars above the pre-pullback frozen high; mere 98% price recovery is not a new episode.",
   "P5_declared_proxy_parameters":{"entry_small_divergence_drawdown_pct":3,
                                   "max_small_divergence_drawdown_pct":15,
                                   "new_impulse_confirmation_daily_closes":2,
                                   "are_exact_original_MD_numeric_rules":False},
   "P2_baseline":full["baseline"],
   "P4b_baseline":{k:p4b_report["P4b_execution"][k] for k in
                    ("closed_trades","return_pct","total_max_dd_daily_pct",
                     "observed_5m_mark_low_max_dd_pct","final_total_wealth")},
   "P5_simulation":s,
   "P5_yearly":full["annual_account"],
   "P5_signal_counts":full["event_gate_counts"],
   "P5_signal_rejection_reasons":full["event_gate_reject_reasons"],
   "P5_entry_rejects":full["intraday_gate_rejects"],
   "P5_5m_confirmation_candidates":full["intraday_confirmations"],
   "case_studies":cases,
   "P5_wallet_transfers":full["account_wallet_transactions"],
   "warning_flags":[
    "Original MD never defines numerical small-divergence threshold or exact impulse reset rule; P5 is an interpretable hypothesis not verified original trader execution",
    "2023-2026 already repeatedly analyzed; differences vs P2/P4b are in-sample diagnostic",
    "Historical Binance official 1d close-to-close leaders are not exact rolling intraday 24h leaderboard",
    "No funding cash flow, liquidation simulation, historic listing availability or bid-ask orderbook",
    "Performance improvements must not cause post-hoc choosing P5 as a champion",
    "Only original history available: no independent visual labeling ground truth for subjective split of small and big disagreement"
    ]}
 out.mkdir(parents=True,exist_ok=True)
 (out/"p5_wave_semantic_report.json").write_text(json.dumps(final,ensure_ascii=False,indent=2),encoding="utf8")
 for name,rows,fields in [
 ("p5_case_daily_replay.csv",d,["symbol","historical_admission_day","historical_breakout_day","utc_day","spot_close",
    "spot_high","spot_low","spot_volume","volume_vs_previous_7d_avg","btc_daily_close",
    "P4b_episode","P4b_reason","P5_episode","P5_reason","P5_event_id",
    "P2_executed_next_5m","P2_execution_pnl","P2_executed_entries"]),
 ("p5_completed_trades.csv",full["new_trades"],["symbol","admission_day","signal_day","entry_utc",
    "exit_utc","buy_points","pullback_event_id","episode","net_pnl","wallet_total_after"]),
 ("p5_daily_nav.csv",full["new_daily_nav"],["utc_date","total_nav","dd_pct"]),
 ("p5_event_eligibility.csv",full["event_signal_diagnostic"],["symbol","admission_day","signal_day",
    "event_id","episode_number","reason","buy2_daily_eligible","retains_other_buy_points"])
 ]:
  with (out/name).open("w",encoding="utf8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
   for row in rows:w.writerow({k:json.dumps(row[k],ensure_ascii=False) if k=="buy_points" and k in row else row.get(k) for k in fields})
 b=final["P2_baseline"];a=final["P4b_baseline"];v=final["P5_simulation"]
 md=["# Bit浪浪P5｜主升浪与小分歧结构语义校准：1369天配对报告","",
     "**原始MD语义优先。现有P5分歧结构为明确标记的研究代理，严禁把已见过的历史盈利差异当成样本外Alpha。**",
     "",
     "## 对照",
     "| 核心口径 | P2（旧每日代理） | P4b（98%恢复即新事件） | P5（仅实质新高确认新一轮） |",
     "|---|---:|---:|---:|",
     f"| 完成交易 | {b['closed_trades']} | {a['closed_trades']} | {v['closed_trades']} |",
     f"| 总收益 | {b['return_pct']:+.3f}% | {a['return_pct']:+.3f}% | {v['return_pct']:+.3f}% |",
     f"| 最大逐日回撤 | {b['daily_dd_pct']:.3f}% | {a['total_max_dd_daily_pct']:.3f}% | {v['total_max_dd_daily_pct']:.3f}% |",
     f"| 5m Mark低价估算回撤 | {b['marklow_dd_pct']:.3f}% | {a['observed_5m_mark_low_max_dd_pct']:.3f}% | {v['observed_5m_mark_low_max_dd_pct']:.3f}% |",
     "",
     "## 原文审计与研究代理区分",
     "- 原始MD只做大盘春夏、历史涨幅前十+三硬门槛、主升浪第一次/第二次小分歧、第3次禁止，5分钟拐点进场和Mark止损；**没有规定“小分歧=回撤3%、恢复98%、15%阈值、连续两日站上前高”**。",
     "- P4b仅凭价格反弹接近之前峰值98%就认为旧回调结束，可能把正常震荡算成新的分歧次数。",
     "- P5将一轮主升浪用结构前高区分：前峰值尚未被连续两根日K收盘突破时，后续回踩仍视同一回调事件；突破后才能进入下一轮分歧。",
     "- 当单个回调深度超过15%研究阈值时，将其视为大分歧，不再用买点二；必须重新在历史时点通过箱体突破等资格确认。",
     "- 同一事件只在合约5分钟真实模拟开仓时消费，买点一、买点三、原P2止损/止盈、三分资金账本不改变。",
     "",
     "## 逐年账户回测",
     "| 年度 | P5年度收益 | P5年内回撤 |","|---|---:|---:|"]
 for y,x in final["P5_yearly"].items():
  md.append(f"| {y} | {x['year_return_pct']:+.3f}% | {x['year_max_drawdown_pct']:.3f}% |")
 md+=["","## 历史时点实证：ALPINE、TWT、ZEC、SPK等",
       "所有案例以其**当时**已经上榜的入选日和此前确认的箱体突破日起算；每个日报行仅用当日及此前的90根完整日K，并交叉记录同期BTC完整日K收盘，不引用未来走势。","",
       "| 案例币种 | 入池日期 | 历史P2成交 | P2贡献（初始总资金单位） | P5对应原交易保留情况 |",
       "|---|---|---:|---:|---|"]
 for x in cases:
  preserved=sum(r["P5_same_entry_executed"] for r in x["P2_signal_day_outcomes"])
  md.append(f"| {x['symbol']} | {x['admission_day']} | {x['P2_original_trades']} | {x['P2_sum_net_pnl']:+.4f} | {preserved}/{x['P2_original_trades']}原成交仍出现 |")
 md+=["",
      "对具体日期的逐根日K、成交量比、历史BTC收盘、P4b/P5分歧编号及原P2盈亏，见 `p5_case_daily_replay.csv`，不是仅用收益表倒推判断。",
      "",
      "## 强制保留的不足",
      "- 这些案例是历史盈亏正反例，属于**模型诊断样本**而非独立人工标注的原作者分歧标准。",
      "- 缺资金费率、历史合约上市状态、真实下单滑点和清算数据；资金回撤数字可能低估真实风险。",
      "- P5规则只在既定P2日线买点二信号的子集上起作用，不保证覆盖原作者本会参与却被旧P2遗漏的买点。",
      "- 历史2026已被多轮查看，不能标称真正样本外；P5即使ROI看起来最好，也不得直接替换生产冠军。",
      "",
      "**P5研究准则：首先比较历史时点入选证据和形态语义一致性，其次比较交易/风险，收益只是结果而非调参目标。**"]
 (out/"p5_wave_semantic_report.md").write_text("\n".join(md)+"\n",encoding="utf8")
 print("P5_WAVE_SEMANTIC_ACCEPTED",v["total_days"],v["closed_trades"],v["return_pct"],
       "cases",len(cases),flush=True)
 return final

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--p4b",type=pathlib.Path,default=pathlib.Path("p4b"))
 ap.add_argument("--output",type=pathlib.Path,default=pathlib.Path("bitlanglang"))
 args=ap.parse_args()
 doc=json.loads((args.p2/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 base=json.loads((args.p2/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 old=json.loads((args.p4b/"p4b_event_entry_report.json").read_text(encoding="utf8"))
 generate(doc,base,old,args.p2,args.output)
if __name__=="__main__":main()
