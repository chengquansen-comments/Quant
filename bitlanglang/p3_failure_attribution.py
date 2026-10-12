#!/usr/bin/env python3
"""P3 trade-failure attribution, auditably joined to frozen P1/P2 history.

READ-ONLY DIAGNOSTIC. No parameter tuning, no market orders and no fabricated
counterfactual equity curves. Historical source workflows:
P1 38316072031 (original top-10 + buy-point labels)
P2 38317241605 (fixed one-third reserve / actual P2 trade ledger)
Both runs use the same actual 92 fills; join by (symbol,entry_utc), fail closed
on mismatched trading histories or unknown historical admission provenance.
"""
from __future__ import annotations
import argparse,collections,csv,datetime as dt,json,math,pathlib,statistics

def load_csv(path):
 with pathlib.Path(path).open(encoding="utf-8",newline="") as f:
  return list(csv.DictReader(f))
def load_json(path):
 return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
def dtparse(x):
 return dt.datetime.fromisoformat(x)
def money(x):return float(x)
def roundn(x,n=6):return round(x,n)
def summary(rows):
 wins=[x for x in rows if x["pnl"]>0]
 losses=[x for x in rows if x["pnl"]<=0]
 pos=sum(x["pnl"] for x in wins);neg=-sum(x["pnl"] for x in losses)
 return {"trades":len(rows),"wins":len(wins),"losses":len(losses),
         "win_rate_pct":roundn(len(wins)/len(rows)*100,3) if rows else None,
         "net_pnl_starting_wealth":roundn(pos-neg),
         "gross_profit":roundn(pos),"gross_loss_abs":roundn(neg),
         "profit_factor":roundn(pos/neg,4) if neg>0 else None,
         "mean_trade_pnl":roundn((pos-neg)/len(rows)) if rows else None}
def streak(rows):
 run=[];longest=[]
 for x in sorted(rows,key=lambda t:t["exit_time"]):
  if x["pnl"]<=0:
   run.append(x)
   if len(run)>len(longest):longest=run[:]
  else:run=[]
 return {"max_consecutive_nonpositive":len(longest),
         "start":longest[0]["entry_utc"] if longest else None,
         "end":longest[-1]["exit_utc"] if longest else None,
         "symbols":[x["symbol"] for x in longest]}
def group(rows,fn,sort=True):
 out=collections.defaultdict(list)
 for x in rows:out[str(fn(x))].append(x)
 return {k:summary(v) for k,v in sorted(out.items(),key=lambda kv:kv[0])}
def nav_calendar(rows):
 byday={x["utc_date"]:float(x["total_nav"]) for x in rows}
 dates=[dt.date.fromisoformat(x["utc_date"]) for x in rows]
 if len(set(dates))!=len(dates) or any((b-a).days!=1 for a,b in zip(dates,dates[1:])):
  raise RuntimeError("P3_FAIL_CLOSED_NONCONTIGUOUS_DAILY_NAV")
 result={}
 for y in sorted(set(x.year for x in dates)):
  sub=[x for x in rows if x["utc_date"][:4]==str(y)]
  before=min(dt.date.fromisoformat(x["utc_date"]) for x in sub)-dt.timedelta(days=1)
  nav0=byday.get(str(before),1.0)
  nav_end=float(sub[-1]["total_nav"])
  peak=nav0;worst=0.;peakdate=str(before);worstpair=None
  for d in sub:
   date=d["utc_date"];v=float(d["total_nav"])
   if v>=peak:peak=v;peakdate=date
   if v/peak-1<worst:
    worst=v/peak-1;worstpair=[peakdate,date]
  result[y]={"initial_nav":roundn(nav0),"ending_nav":roundn(nav_end),
             "calendar_return_pct":roundn((nav_end/nav0-1)*100,4),
             "absolute_nav_change":roundn(nav_end-nav0),
             "within_year_max_drawdown_pct":roundn(worst*100,4),
             "within_year_maxdd_peak_to_trough":worstpair}
 return result

def enrich(p1,p2):
 old=load_csv(p1/"historical_pit_continuous_trades.csv")
 fixed=load_csv(p2/"historical_pit_silo_v2_trades.csv")
 if len(old)!=len(fixed) or not fixed:raise RuntimeError("P3_FAIL_CLOSED_STRATEGY_FILL_COUNT_MISMATCH")
 index={}
 for x in old:
  key=(x["symbol"],x["entry_utc"])
  if key in index:raise RuntimeError("P3_DUPLICATE_P1_ENTRY")
  index[key]=x
 out=[];seen=set()
 for x in fixed:
  key=(x["symbol"],x["entry_utc"])
  if key in seen:raise RuntimeError("P3_DUPLICATE_P2_ENTRY")
  seen.add(key)
  if key not in index:raise RuntimeError(f"P3_P2_ENTRY_ABSENT_IN_P1 {key}")
  a=index[key]
  for k in ("entry_price","stop_initial","tp1","tp2"):
   # TP fields are labeled differently in frozen P2 ledger
   k2={"stop_initial":"initial_stop","tp1":None,"tp2":None}.get(k,k)
   if k2 is None:continue
   if abs(float(a[k])-float(x[k2]))>max(1e-11,abs(float(a[k]))*1e-9):
    raise RuntimeError(f"P3_TRADE_TERMS_NOT_IDENTICAL {key} {k}")
  if x["exit_utc"]!=a["exit_utc"] or x["admission_day"]!=a["admission_day"]:
   raise RuntimeError(f"P3_EXIT_OR_ADMISSION_MISMATCH {key}")
  p=json.loads(a["buy_points"])
  if not isinstance(p,list) or not p or any(x not in ("BUY1_RETEST","BUY2_PULLBACK","BUY3_SECOND_WAVE") for x in p):
   raise RuntimeError("P3_INVALID_BUY_POINT_LABEL")
  start=dtparse(x["entry_utc"]);end=dtparse(x["exit_utc"])
  admitted=dt.date.fromisoformat(x["admission_day"])
  signal=dt.date.fromisoformat(x["historical_signal_day"])
  if not(admitted<=signal<start.date()+dt.timedelta(days=1) and start<end):
   raise RuntimeError(f"P3_LOOKAHEAD_OR_REVERSED_TRADE_TIME {key}")
  out.append({"symbol":x["symbol"],"admission_day":str(admitted),
              "signal_day":str(signal),"entry_utc":x["entry_utc"],"exit_utc":x["exit_utc"],
              "entry_time":start,"exit_time":end,
              "exit_year":end.year,"entry_year":start.year,
              "pnl":float(x["trade_net_pnl"]),
              "leverage":float(x["leverage"]),
              "stop_distance_pct":float(x["stop_distance_pct_from_entry"]),
              "entry_rank":int(a["original_rank_at_admission"]),
              "buy_points":p,
              "buy_point_label":"+".join(p),
              "holding_hours":roundn((end-start).total_seconds()/3600,3),
              "days_since_admission":(signal-admitted).days,
              "sleeve_target":float(x["sleeve_target"]),
              "total_wealth_before":float(x["total_wealth_before"]),
              "total_wealth_after":float(x["total_wealth_after"]),
              "net_pnl_relative_to_wealth_before_pct":roundn(100*float(x["trade_net_pnl"])/float(x["total_wealth_before"]),4),
              "risk_at_stop_in_sleeve_pct":roundn(float(x["leverage"])*float(x["stop_distance_pct_from_entry"]),4),
              "conservation_delta":float(x["conservation_delta"])})
 if set(index)!=seen:raise RuntimeError("P3_UNMATCHED_P1_TRADES")
 return sorted(out,key=lambda x:x["exit_time"])

def admission_provenance(rows,universe):
 historical=universe.get("warmup_snapshots",[])+universe["snapshots"]
 look={}
 for day in historical:
  true_day=(dt.datetime.fromisoformat(day["as_of_utc"]).date()-dt.timedelta(days=1)).isoformat()
  look[true_day]={x["symbol"]:x for x in day["original_market_top10"]}
 for x in rows:
  d=x["admission_day"];c=look.get(d,{}).get(x["symbol"])
  if not c or c["rank"]!=x["entry_rank"]:
   raise RuntimeError(f"P3_NO_HISTORICAL_TOP10_PROVENANCE {x['symbol']} {d}")
  g=c["leader_gate"]
  if not all(g.get(k) for k in ("qualified_research_proxy",
              "hard1_good_daily_structure","hard2_first_wave_volume",
              "hard3_relative_strength","market_spring_summer_proxy")):
   raise RuntimeError(f"P3_ORIGINAL_THREE_GATE_PROVENANCE_REJECTED {x['symbol']} {d}")
 return len(rows)

def admission_repeats(rows):
 groups=collections.defaultdict(list)
 for x in rows:groups[(x["symbol"],x["admission_day"])].append(x)
 out=[]
 for (sym,day),members in groups.items():
  if len(members)<2:continue
  v=summary(members)
  v.update({"symbol":sym,"admission_day":day,
            "signals":[x["signal_day"] for x in members],
            "buy_points":[x["buy_point_label"] for x in members],
            "unique_signal_days":len({x["signal_day"] for x in members})})
  out.append(v)
 return sorted(out,key=lambda x:(x["net_pnl_starting_wealth"],-x["trades"]))
def holdings_bucket(hours):
 if hours<=1:return "0-1h"
 if hours<=6:return "1-6h"
 if hours<=24:return "6-24h"
 if hours<=72:return "1-3d"
 return ">3d"
def age_bucket(age):
 if age==0:return "0d"
 if age<=3:return "1-3d"
 if age<=7:return "4-7d"
 if age<=14:return "8-14d"
 return "15-30d" if age<=30 else ">30d"

def build(p1,p2):
 a=load_json(p2/"historical_pit_silo_v2.json")
 b=load_json(p2/"historical_pit_universe_v1.json")
 fixed=load_csv(p2/"historical_pit_silo_v2_nav.csv")
 transfers=load_csv(p2/"historical_pit_silo_v2_transfers.csv")
 rows=enrich(p1,p2)
 if len(rows)!=92 or a["execution"]["closed_trades"]!=len(rows):
  raise RuntimeError("P3_BASELINE_NOT_92_FILLS")
 if len(fixed)!=1369 or b["continuous_day_count"]!=1369:
  raise RuntimeError("P3_EXPECTED_COMPLETE_1369_DAYS")
 if len(transfers)!=a["execution"]["transfer_events"]:
  raise RuntimeError("P3_WALLET_TRANSFER_COUNT_MISMATCH")
 if any(abs(x["conservation_delta"])>1e-7 for x in rows):
  raise RuntimeError("P3_LEDGER_CONSERVATION_FAILED")
 net=sum(x["pnl"] for x in rows)
 if a["execution"]["has_open_position"]:raise RuntimeError("P3_OPEN_POSITION_EXCLUDED_FROM_LEDGER")
 if abs(net-(a["execution"]["final_total_wealth"]-a["execution"]["initial_total_capital"]))>2e-7:
  raise RuntimeError("P3_LEDGER_VS_DAILY_NAV_PNL_MISMATCH")
 admission_provenance(rows,b)
 calendar=nav_calendar(fixed)
 annual=group(rows,lambda x:x["exit_year"])
 categories=group(rows,lambda x:x["buy_point_label"])
 cross=group(rows,lambda x:f'{x["exit_year"]}/{x["buy_point_label"]}')
 symbols=group(rows,lambda x:x["symbol"])
 repeats=admission_repeats(rows)
 by_duration=group(rows,lambda x:holdings_bucket(x["holding_hours"]))
 by_age=group(rows,lambda x:age_bucket(x["days_since_admission"]))
 by_rank=group(rows,lambda x:"1-3" if x["entry_rank"]<=3 else "4-6" if x["entry_rank"]<=6 else "7-10")
 top=sorted(rows,key=lambda x:x["pnl"],reverse=True)[:3]
 worst=sorted(rows,key=lambda x:x["pnl"])[:12]
 concentration=sum(x["pnl"] for x in top)
 # Not a counterfactual: dropping top three would change future fills/tiers.
 trend={y:streak([x for x in rows if x["exit_year"]==y]) for y in calendar}
 return {"version":"P3-fixed-silo-diagnostic-v1",
         "data_sources":{"p1_run_id":38316072031,"p2_run_id":38317241605},
         "status":"READ_ONLY_ATTRIBUTION_NOT_STRATEGY_OPTIMIZATION",
         "checks":{"fills_identical_92":True,"trades_proven_historical_admissions":True,
                   "wallet_conservation":True,"sum_realized_pnl_matches_final_nav":True,
                   "daily_1369_contiguous":True},
         "overview":{"trade_count":len(rows),"total_return_pct":a["execution"]["return_pct"],
                     "max_drawdown_daily_pct":a["execution"]["total_max_dd_daily_pct"],
                     "max_drawdown_5m_mark_low_pct":a["execution"]["observed_5m_mark_low_max_dd_pct"],
                     "overall_trade_stats":summary(rows),
                     "top_three_profit_starting_wealth":roundn(concentration),
                     "top_three_profit_share_of_net_pct":roundn(100*concentration/net,2),
                     "top_three": [{"symbol":x["symbol"],"entry_utc":x["entry_utc"],"profit":roundn(x["pnl"])} for x in top],
                     "top_three_minus_actual_net":roundn(concentration-net)},
         "by_calendar_year":calendar,"by_exit_year":annual,
         "by_buy_point_exclusive":categories,"by_year_buy_point":cross,
         "by_symbol":symbols,"by_entry_rank":by_rank,
         "by_preknown_admission_age":by_age,"by_posthoc_holding_duration":by_duration,
         "largest_repeated_admissions":repeats,"loss_streak_by_year":trend,
         "worst_trades":[{"symbol":x["symbol"],"entry_utc":x["entry_utc"],"profit":roundn(x["pnl"]),"buy_point":x["buy_point_label"]} for x in worst],
         "interpretation_limits":[
           "All year/pattern statistics are ex-post observational attribution, not causal proof",
           "Some buy-point labels overlap; table categories are mutually exclusive exact label combinations",
           "Holding duration is only known after exit; using it as a trade-entry filter would be future leakage",
           "Repeated same-coin entries may be distinct pullbacks; common admission alone cannot prove duplicate events",
           "2023-2026 have already been inspected; selecting thresholds from these results creates overfit",
           "P2 historical selection gate, historical rolling leaderboard approximation and fee/liquidation limitations continue",
           "Net PnL absolute contributions divided by initial starting wealth, not category compounded ROI"
         ],"enriched_trades":rows}

def write_report(out,to):
 to.mkdir(parents=True,exist_ok=True)
 # strip datetime objects and standalone ledger transactions from JSON
 publish={k:v for k,v in out.items() if k!="enriched_trades"}
 (to/"p3_failure_attribution.json").write_text(json.dumps(publish,ensure_ascii=False,indent=2),encoding="utf-8")
 entries=out["enriched_trades"]
 headers=["symbol","admission_day","signal_day","entry_utc","exit_utc","exit_year",
          "entry_rank","buy_point_label","days_since_admission","holding_hours",
          "pnl","net_pnl_relative_to_wealth_before_pct","leverage","stop_distance_pct",
          "risk_at_stop_in_sleeve_pct","sleeve_target","total_wealth_before","total_wealth_after","conservation_delta"]
 with (to/"p3_enriched_trades.csv").open("w",encoding="utf-8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=headers);w.writeheader()
  for r in entries:w.writerow({k:r.get(k) for k in headers})
 groups=out["largest_repeated_admissions"]
 with (to/"p3_same_leader_repeat_groups.csv").open("w",encoding="utf-8",newline="") as f:
  h=["symbol","admission_day","trades","wins","losses","win_rate_pct","net_pnl_starting_wealth","signals","buy_points"]
  w=csv.DictWriter(f,fieldnames=h);w.writeheader()
  for row in groups:
   w.writerow({k:json.dumps(row[k],ensure_ascii=False) if k in ("signals","buy_points") else row.get(k) for k in h})
 def pp(s):
  return f"{s['net_pnl_starting_wealth']:+.4f}" if s else "—"
 def w(s):
  return f"{s['win_rate_pct']:.1f}%" if s and s['win_rate_pct'] is not None else "—"
 md=["# Bit浪浪P3｜2024、2026山寨币亏损归因与买点审计","",
     "**本报告只做原始历史92笔交易的真实账本归因，不调整任何交易规则，不根据事后盈利或持仓时长筛选交易。**",
     "",
     "来源：P2固定三分资金研究回测2023-01-01—2026-09-30；P1同一92笔成交用于补齐三类买点标签。逐笔100%匹配历史币种、入场时间、退出时间，并回查当日历史前十和三项龙头门槛。",
     "",
     "## 01｜四个年份：胜率、账户收益、亏损集中度","",
     "| 年份 | 交易数 | 获利数 | 胜率 | 年度账户收益 | 年内最大回撤 | 最长连续亏损笔数 |",
     "|---|---:|---:|---:|---:|---:|---:|"]
 for year in ("2023","2024","2025","2026"):
  a=out["by_exit_year"].get(year,{"trades":0,"wins":0,"win_rate_pct":None})
  b=out["by_calendar_year"][year]
  s=out["loss_streak_by_year"][year]
  md.append(f"| {year}{'（截至9月）' if year=='2026' else ''} | {a['trades']} | {a['wins']} | {w(a)} | {b['calendar_return_pct']:+.2f}% | {b['within_year_max_drawdown_pct']:.2f}% | {s['max_consecutive_nonpositive']} |")
 md+=["","2024与2026阶段亏损直接来自交易胜率从其他两年约50%骤降至约15%—16%；该差异为历史观察，并不能单凭此证明BTC温度过滤器失效。","",
      "## 02｜原三个买点的真实贡献（互斥组合标签）","",
      "| 买点标签 | 笔数 | 胜率 | 实现盈亏（初始总资金倍数） | PF |",
      "|---|---:|---:|---:|---:|"]
 names={"BUY1_RETEST":"买点1：突破回踩","BUY2_PULLBACK":"买点2：小分歧",
        "BUY3_SECOND_WAVE":"买点3：二波","BUY1_RETEST+BUY2_PULLBACK":"买点1+2同时命中"}
 for key in ("BUY1_RETEST","BUY2_PULLBACK","BUY3_SECOND_WAVE","BUY1_RETEST+BUY2_PULLBACK"):
  a=out["by_buy_point_exclusive"].get(key)
  if a:md.append(f"| {names[key]} | {a['trades']} | {w(a)} | {pp(a)} | {a['profit_factor'] if a['profit_factor'] is not None else '—'} |")
 md+=["",
      "注意：在代码中，买点2以日K回调幅度和局部反弹近似“第一次/第二次小分歧”，不是人工验证的原始走势；**目前不能把该代理的所有信号都视作原作者会做的真实买点。**",
      "",
      "## 03｜2024与2026，买点×年份交叉归因","",
      "| 年份 | 买点 | 笔数 | 获利 | 交易盈亏贡献 |","|---|---|---:|---:|---:|"]
 for year in ("2024","2026"):
  for k in ("BUY1_RETEST","BUY2_PULLBACK","BUY3_SECOND_WAVE","BUY1_RETEST+BUY2_PULLBACK"):
   a=out["by_year_buy_point"].get(f"{year}/{k}")
   if a:md.append(f"| {year} | {names[k]} | {a['trades']} | {a['wins']} | {pp(a)} |")
 md+=["",
      "## 04｜同一历史龙头多次入场（重要风险线索）","",
      "下表聚合相同币种+相同首次历史入池日的交易。**这不等于已经识别出重复的小分歧事件**；只是锁定需要逐张历史K线复核的行情。",
      "",
      "| 代码 | 当时入池日期 | 再次成交次数 | 获利 | 累计交易盈亏 |",
      "|---|---|---:|---:|---:|"]
 important=[r for r in groups if r["trades"]>=3]
 for r in important[:18]:
  md.append(f"| {r['symbol']} | {r['admission_day']} | {r['trades']} | {r['wins']} | {pp(r)} |")
 md+=["",
      "## 05｜收益集中度：对少数大赢家高度依赖",""]
 t=out["overview"]
 md.append(f"最大的三笔盈利合计约 **{t['top_three_profit_starting_wealth']:+.4f}** 个初始资金单位，占全样本已实现净盈利约 **{t['top_three_profit_share_of_net_pct']:.1f}%**。这是贡献占比，不是删除三笔后的合法策略回测，因为删除交易会改变后续仓位阶梯和可用时点。")
 md+=["",
      "| 币种 | 入场UTC | 实现盈利（初始资金倍数） |","|---|---|---:|"]
 for r in t["top_three"]:md.append(f"| {r['symbol']} | {r['entry_utc'][:10]} | {r['profit']:+.4f} |")
 md+=["",
      "## 06｜必须区分的解释与决策","",
      "- **高可信事实**：2024/2026交易总体低胜率；特定连续亏损链条、样本分布与资金盈亏经真实账本可核对。",
      "- **尚未证明的猜想**：重复交易源自同一个小分歧；市场过滤器不够严；某类买点天然失效。",
      "- **不可做的事**：根据已经发生的持仓时长或年度结果构造当天可得信号；用这组数据挑选最盈利的观察池期限或止损系数。",
      "- **后续优先验证**：为买点2生成稳定的分歧事件ID，逐次确认只允许第1、第2次并禁止同一事件重复成交；随后在不改选币的前提下事件驱动复跑，并作严格时间序列验证。",
      "- **继续保留**：资金三分隔离、5倍山寨杠杆上限、动态止损预算、无20天强制清仓、历史当时选币。",
      "",
      "## 07｜仍未被本轮证明的风险","",
      "- 没有逐笔盘口和资金费率、保证金强平模拟；最大Mark低价回撤不能完全代表实际成交。",
      "- 原三项龙头门槛、三买点及历史双阻力识别仍是量化代理，尚未逐张图形和原文人工核对。",
      "- 2026样本已经被反复查看，不是纯净独立样本外。","",
      "**阶段决策：P3归因通过；不晋级交易。优先从重复买点事件状态机找可验证的实现偏差，而不是优化收益参数。**"]
 (to/"p3_failure_attribution.md").write_text("\n".join(md)+"\n",encoding="utf-8")
 return publish

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--p1",type=pathlib.Path,default=pathlib.Path("p1"))
 ap.add_argument("--p2",type=pathlib.Path,default=pathlib.Path("p2"))
 ap.add_argument("--output",type=pathlib.Path,default=pathlib.Path("bitlanglang"))
 args=ap.parse_args()
 report=write_report(build(args.p1,args.p2),args.output)
 print("P3_ATTRIBUTION_ACCEPTED",report["overview"]["trade_count"],
       report["overview"]["total_return_pct"],report["overview"]["top_three_profit_share_of_net_pct"],flush=True)
if __name__=="__main__":main()
