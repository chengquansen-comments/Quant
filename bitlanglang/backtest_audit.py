#!/usr/bin/env python3
"""History coverage audit. Never fabricate performance from today's selected winner universe."""
import datetime as dt,json,pathlib
P=pathlib.Path(__file__).parent
d=json.loads((P/"evidence.json").read_text(encoding="utf8"))
r={"status":"INSUFFICIENT_UNBIASED_HISTORICAL_UNIVERSE","source":d.get("source"),"collected_utc":d.get("collected_utc"),
   "coverage":[],"independent_walk_forward":False,"completed_trades":None,"historical_return_pct":None,
   "max_drawdown_pct":None,"win_rate":None,"false_positive_rate":None,
   "requirements":["历史每日日终排名（防止当前榜单幸存者偏差）","每个候选的完整当时日K及5分钟K","合约历史标记价与手续费/滑点/资金费率","过去与未来不交叉的样本外区间"],
   "reason":"当前前十是当日筛出的币种；不能以今天的赢家倒填历史排名，更不能声称有可信策略收益回测。"}
for sym,parts in d.get("coins",{}).items():
 if sym.startswith(("BTC","ETH")):continue
 m=parts.get("5m",[]);one=parts.get("1d",[])
 r["coverage"].append({"symbol":sym,"daily_closed_bars":len(one),"five_min_closed_bars":len(m),
                       "five_min_coverage_days":round((m[-1]["ts"]-m[0]["ts"])/86400000,2) if len(m)>1 else 0})
(P/"backtest_audit.json").write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
print("BACKTEST_AUDIT",r["status"],"symbols",len(r["coverage"]))
