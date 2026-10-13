#!/usr/bin/env python3
"""P8b historical Binance settlement-vs-exit 5m-bar timing sensitivity.

Official funding records have millisecond stamps. P2 historical fills are
represented at 5m bar start; the true intrabar stop/limit execution may
precede or follow a funding timestamp inside that bar. Do NOT silently count
such bars as exact.

Compare TWO FULL 1369d funded-wallet replays (same 92 historically selected
trades, dynamic tier/wallets), only changing whether an official funding
event ON the final 5m exit bar is booked:
  A (P8): all settlements at 5m OPEN before bar's stop/TP.
  B (P8b): only official events with entry < event < original exit timestamp,
           except the P7 recorded TP1-partial same-bar event is still included.

P8b uses original frozen P2 exit time as an AFTER-THE-FACT research scenario;
it is not a lookahead-free live execution policy, alpha, or strategy.
"""
from __future__ import annotations
import argparse,csv,json,pathlib
import p8_funding_integrated_backtest as p8

ROOT=pathlib.Path(__file__).parent

def study(p2_dir,control_file):
 manifest=json.loads((p2_dir/"historical_pit_universe_v1.json").read_text(encoding="utf8"))
 baseline=json.loads((p2_dir/"historical_pit_silo_v2.json").read_text(encoding="utf8"))
 p8a=json.loads(control_file.read_text(encoding="utf8"))
 if p8a["P8_full_funded_account"]["closed_trades"]!=92 or p8a["P8_full_funded_account"]["official_funding_settlement_events"]!=385:
  raise RuntimeError("P8b_NOT_FROZEN_P8_385_SETTLEMENT_BASELINE")
 if p8a.get("funding_exit_bar_settlement_policy","bar_open_before_exit")!="bar_open_before_exit":
  raise RuntimeError("P8b_WRONG_P8_EVENT_ORDER_CONTROL")
 alt,sim,archive,_,_=p8.simulate(manifest,baseline,p2_dir,settlement_policy="strictly_pre_original_exit")
 s=sim["summary"]
 if not alt["paired_trade_path_proof"]["exact_same_fills"] or s["closed_trades"]!=92:
  raise RuntimeError("P8b_FULL_REPLAY_NOT_IDENTICAL_EXECUTION_PATH")
 if s["official_funding_settlement_events"]!=380:
  raise RuntimeError(f"P8b_PRE_EXIT_EVENTS_MUST_MATCH_P7_SHADOW_COUNT {s['official_funding_settlement_events']}")
 frozen=p8a["P8_full_funded_account"]
 if abs(s["official_funding_cashflow"]-(-.0038242056))>1e-8:
  raise RuntimeError(f"P8b_P7_FROZEN_EXPOSURE_CASHFLOW_DIFFERED {s['official_funding_cashflow']}")
 # No future outcome is used by entry logic. The 5 additional events
 # stem exactly from ex-post exit-candle settlement-order ambiguity.
 out={"version":"P8b_funding_settlement_intrabar_sensitivity_v1",
      "status":"RESEARCH_ONLY_NO_LIVE_APPROVAL",
      "source_runs":{"P2":38317241605,"P7":38326664772,
                     "P8_funding_before_exit":38328127944},
      "historical_dates":manifest["study_dates"],
      "P2_without_official_funding":{"return_pct":baseline["execution"]["return_pct"],
                                     "daily_max_drawdown_pct":baseline["execution"]["total_max_dd_daily_pct"]},
      "P8_funding_before_exit":frozen,
      "P8b_strict_pre_original_exit":s,
      "intersecting_funding_exit_5m_bar_events":frozen["funding_same_bar_intrabar_exit_order_uncertain"],
      "extra_events_only_P8_before_exit":frozen["official_funding_settlement_events"]-s["official_funding_settlement_events"],
      "difference_in_terminal_wealth_before_vs_strict":round(frozen["final_total_wealth"]-s["final_total_wealth"],10),
      "difference_in_return_percentage_points":round(frozen["return_pct"]-s["return_pct"],6),
      "recomputed_P8b_annual_returns":alt["annual_returns"],
      "fixed_92_original_trade_provenance":alt["paired_trade_path_proof"],
      "source_funding_archive_months":len(archive),
      "assumptions":["Both are full dynamic 1369d fixed-sleeve wallets, not shadow fee subtraction",
                     "P8 books funding at the 5m bar open, before any possible TP/stop of that bar",
                     "P8b uses frozen P2 actual exit 5m timestamp ONLY for after-the-fact sensitivity; not a strategy rule",
                     "TP1 partial in same 5m candle can be ambiguous even when event is strictly before later final exit",
                     "Neither treatment reproduces exchange intrabar execution sequencing without tick-level mark and individual fills",
                     "No historical official liquidation brackets, contract TRADING status or orderbook replay"]}
 return out,sim

def save(result,sim,where):
 where.mkdir(parents=True,exist_ok=True)
 (where/"p8b_exitbar_funding_sensitivity.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
 with (where/"p8b_strict_original_preexit_daily_nav.csv").open("w",encoding="utf8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=["utc_date","total_nav","dd_pct"]);w.writeheader();w.writerows(sim["daily_nav"])
 with (where/"p8b_funded_strict_preexit_trade_ledger.csv").open("w",encoding="utf8",newline="") as f:
  cols=["symbol","historical_signal_day","admission_day","entry_utc","exit_utc",
        "sleeve_target","leverage","notional","funding_settlements","funding_cashflow",
        "trade_net_pnl","total_wealth_after","reserve_after","conservation_delta"]
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
  for row in sim["trades"]:w.writerow({k:row.get(k) for k in cols})
 a=result["P8_funding_before_exit"];b=result["P8b_strict_pre_original_exit"]
 md=["# Bit浪浪P8b｜官方历史Funding在离场5m K线内的结算顺序敏感性","",
     "**P8与P8b均是完整1369天官方历史资金费率入账重回测，92笔交易逐笔同币同入场/出场；只对最后一根离场K线的Funding先后顺序作研究情景。**",
     "",
     "| 研究口径 | P2不计实际Funding | P8：5m先结算再离场 | P8b：仅记冻结离场时点之前的结算 |",
     "|---|---:|---:|---:|",
     f"| 全期模拟收益 | {result['P2_without_official_funding']['return_pct']:+.4f}% | {a['return_pct']:+.4f}% | {b['return_pct']:+.4f}% |",
     f"| 每日最大回撤 | {result['P2_without_official_funding']['daily_max_drawdown_pct']:.4f}% | {a['total_max_dd_daily_pct']:.4f}% | {b['total_max_dd_daily_pct']:.4f}% |",
     f"| 资金费率净现金流/初始资金 | 0 | {a['official_funding_cashflow']:+.8f} | {b['official_funding_cashflow']:+.8f} |",
     f"| 资金费率入账事件 | 0 | {a['official_funding_settlement_events']} | {b['official_funding_settlement_events']} |",
     f"| 92笔逐笔完整交易复验 | 是 | 是 | 是 |",
     "",
     f"同5m K线资金费率与潜在止盈/止损交叉事件：{result['intersecting_funding_exit_5m_bar_events']}次；P8在退出所在5m bar多结算了{result['extra_events_only_P8_before_exit']}笔。",
     f"完整资金复算后两情景累计收益差仅 **{result['difference_in_return_percentage_points']:+.4f}个百分点**；这不等于真实毫秒级费率、强平成交误差上界。",
     "",
     "P8b用冻住的P2历史退出时间作为**事后情景分界**，只是敏感性测试，不是交易当时可用的信息。不能反向训练更优交易信号。",
     "实际资金费率虽然来源于Binance官方结算记录，但结算用Mark是5分钟开盘价代理，真实离场先后需更细的成交记录。",
     "",
     "**研究结论：仅资金费率的加入未显著改变P2收益；真正未验证的风险仍是极端暴跌强平、历史合约可交易资格和盘口滑点。保持NO_LIVE。**"]
 (where/"p8b_exitbar_funding_sensitivity.md").write_text("\n".join(md)+"\n",encoding="utf8")
 print("P8b_FULL_SENSITIVITY_ACCEPTED",b["total_days"],b["closed_trades"],
       b["return_pct"],b["official_funding_settlement_events"],
       result["difference_in_return_percentage_points"],flush=True)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--control",type=pathlib.Path,default=pathlib.Path("p8/p8_full_funded_account.json"))
 ap.add_argument("--output",type=pathlib.Path,default=ROOT)
 args=ap.parse_args()
 r,s=study(args.p2,args.control)
 save(r,s,args.output)
if __name__=="__main__":main()
