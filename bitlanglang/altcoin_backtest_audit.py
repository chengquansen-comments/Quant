#!/usr/bin/env python3
"""Post-run audit of real Binance altcoin research transactions; no external calls."""
import collections,json,pathlib,statistics
P=pathlib.Path(__file__).parent
d=json.loads((P/"altcoin_historical_v1.json").read_text(encoding="utf8"))
def evaluate():
 out={"version":"v0.2-altcoin-audit","source_run_status":d["status"],"verified_universe_size":len(d["universe"]),
      "live_approval":"REJECTED_UNTIL_UNBIASED_RANKING_AND_RISK_VALIDATION",
      "cost_sensitivity_bps":[10,20,40,60],"periods":{}}
 for period,p in d["periods"].items():
  tr=p["result"]["trades"]
  returns=[x["pnl_portfolio"]/x["portfolio_before"] for x in tr]
  gain=sum(max(x,0) for x in returns);loss=-sum(min(x,0) for x in returns)
  bytype=collections.Counter(x["pattern"] for x in tr)
  ends=collections.Counter(e["what"] for x in tr for e in x["exit_events"])
  sensitivity=[]
  for bps in out["cost_sensitivity_bps"]:
   nav=1.0;peak=1.0;dd=0.0
   for t in tr:
    # Infer gross notional return from the saved 20bp baseline trade ledger.
    original_gross=t["pnl_portfolio"]/t["notional"]+d["cost_bps_roundtrip_notional"]/10000
    nav*=1+t["leverage"]/3*(original_gross-bps/10000)
    peak=max(peak,nav);dd=min(dd,nav/peak-1)
   sensitivity.append({"roundtrip_bps":bps,"return_pct":round((nav-1)*100,3),
                       "closed_trade_max_dd_pct":round(dd*100,3)})
  out["periods"][period]={"trades":len(tr),"net_return_pct":p["result"]["return_pct"],
                        "closed_trade_max_dd_pct":p["result"]["closed_trade_max_dd_pct"],
                        "profit_factor_trade_returns":round(gain/loss,3) if loss else None,
                        "win_rate_pct":p["result"]["win_rate_pct"],
                        "mean_trade_portfolio_pct":round(statistics.mean(returns)*100,3) if returns else None,
                        "median_trade_portfolio_pct":round(statistics.median(returns)*100,3) if returns else None,
                        "buy_point_counts":dict(bytype),"exit_leg_counts":dict(ends),
                        "daily_all_pass":p["stage_counts"].get("daily_all",0),"cost_sensitivity":sensitivity}
 return out
r=evaluate()
(P/"altcoin_historical_v1_audit.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
a=r["periods"]["research_2025"];b=r["periods"]["holdout_2026"]
lines=["# 山寨币历史回测核查 v0.2","","**这是16个固定币种的研究池回测，不是历史全市场真实涨幅榜回测。2026表现为负，不批准生产启用。**","",
 "## 2025研究期 vs 2026时间留出","",
 "| 口径 | 2025 | 2026 |","|---|---:|---:|",
 f"| 交易数 | {a['trades']} | {b['trades']} |",
 f"| 净收益 | {a['net_return_pct']:+.3f}% | {b['net_return_pct']:+.3f}% |",
 f"| 已平仓权益回撤 | {a['closed_trade_max_dd_pct']:.3f}% | {b['closed_trade_max_dd_pct']:.3f}% |",
 f"| 胜率 | {a['win_rate_pct']:.2f}% | {b['win_rate_pct']:.2f}% |",
 f"| Profit Factor | {a['profit_factor_trade_returns']} | {b['profit_factor_trade_returns']} |",
 "","## 三买点实际样本","","| 买点 | 2025 | 2026 |","|---|---:|---:|"]
for key,title in [("BUY1_RETEST","突破回踩"),("BUY2_PULLBACK","小分歧"),("BUY3_SECOND_WAVE","二波")]:
 lines.append(f"| {title} | {a['buy_point_counts'].get(key,0)} | {b['buy_point_counts'].get(key,0)} |")
lines += ["","## 交易成本压力测试（复算原有交易路径，不重新优化信号）","",
 "| 往返bps | 2025收益 | 2026收益 |","|---:|---:|---:|"]
for x,y in zip(a["cost_sensitivity"],b["cost_sensitivity"]):
 lines.append(f"| {x['roundtrip_bps']} | {x['return_pct']:+.3f}% | {y['return_pct']:+.3f}% |")
lines+=["","## 重要研究边界","","- 当时真实全市场涨幅榜未重建；16币池是事后固定的研究集合，存在幸存者和抽样偏差。","- 5分钟合约成交K线+mark价格已使用，但funding、交易容量、交易所退市/停牌与保证金清算模型未全量实现。","- 最大回撤按已平仓交易NAV计算，会低估持仓中的最大浮亏。","- 2026区间已被观察过，只能称时间留出检验，不应被反复用来选择参数。","- 买点1和3样本数量远远不足，现阶段不能评价其Alpha。","",
 "**策略判定：不晋级；下一阶段优先解决无偏历史涨幅榜和全账户逐5分钟盯市回撤。**"]
(P/"altcoin_historical_v1_audit.md").write_text("\n".join(lines)+"\n",encoding="utf8")
print("ALTCOIN_AUDIT_COMPLETED",a["trades"],b["trades"],a["net_return_pct"],b["net_return_pct"])
