#!/usr/bin/env python3
"""Bit浪浪 original uploaded MD daily: source-fidelity-first, never fake fills.

Primary source: Bit浪浪4000万交易系统核心逻辑拆解_完整版(2).md
Only reported numeric conditions from original: >=14d box, >3x previous 7d
volume, <=3% box retest, first/second small pullback ONLY, 5m low + three
non-breaking bars + separate bullish close above preceding high, stop 0.5-1%
below low, 3R dual targets, 5x alt ceiling, fixed one-third collateral.

Original top10 is immutable: no replacing newer/illiquid rank5 with rank11.
A snapshot alone does not verify season, 3 structural leader requirements,
first/second divergence, 3rd buy point, or sustained watchlist admission.
Missing verified mark, price targets or full conditions -> NO NEW ENTRY.
"""
import argparse,datetime as dt,json,math,pathlib
import original_md_diagnostics as diagnostics

SOURCE="Bit浪浪4000万交易系统核心逻辑拆解_完整版(2).md"
VERSION="original-md-daily-season-and-three-gates-v2"

def f(v):
 x=float(v)
 if not math.isfinite(x):raise ValueError("NONFINITE_EXCHANGE_DATA")
 return x

def timestamp(s):return dt.datetime.fromisoformat(s.replace("Z","+00:00"))

def pct(c,p):return 100*(f(c)/f(p)-1) if f(p)>0 else None

def txt(v,precision=2,sign=True):
 if v is None:return "未随采集证据保存"
 return f"{v:+.{precision}f}" if sign else f"{v:.{precision}f}"

def original_ten(e):
 symbols=e.get("selection",{}).get("original_top10") or []
 if len(symbols)!=10 or len(set(symbols))!=10:
  raise RuntimeError("ORIGINAL_TOP10_INCOMPLETE_NO_BACKFILL")
 ticker={}
 for t in e.get("top10",[]):
  ticker[t.get("symbol",t.get("instId"))]=t
 for t in e.get("selection",{}).get("original_top10_details",[]):
  ticker[t["symbol"]]=t
 now=int(timestamp(e["collected_utc"]).timestamp()*1000)
 out=[]
 for rank,sym in enumerate(symbols,1):
  item=ticker.get(sym,{})
  gain=item.get("priceChangePercent")
  if gain is None and item.get("last") and item.get("open24h"):
   gain=pct(item["last"],item["open24h"])
  history=sorted((x for x in (e.get("original_top10_daily",{}).get(sym) or e.get("coins",{}).get(sym,{}).get("1d",[]))
                  if int(x["close_ts"])<=now),key=lambda x:int(x["ts"]))
  if len({x["ts"] for x in history})!=len(history):
   raise RuntimeError("DUPLICATE_COMPLETE_DAILY_CANDLE")
  sufficient=len(history)>=90
  ratio=None;box_hi=None;breakout=False
  if sufficient:
   last=history[-1]
   base=history[-15:-1]
   box_hi=max(f(v["high"]) for v in base)
   vols=[f(v["volume"]) for v in history[-8:-1]]
   ratio=f(last["volume"])/(sum(vols)/7) if sum(vols)>0 else None
   breakout=(f(last["close"])>box_hi and ratio is not None and ratio>=3)
  out.append({"rank":rank,"symbol":sym,"rolling_24h_gain_pct":f(gain) if gain is not None else None,
              "has_90_complete_daily":sufficient,"daily_count":len(history),
              "reference_14d_ceiling":box_hi,"daily_volume_vs_previous_7d":ratio,
              "today_3x_box_breakout_diagnostic_only":breakout})
 return out

def make(e,paper=None):
 if e.get("status")!="COLLECTED":raise RuntimeError("EXCHANGE_EVIDENCE_NOT_COLLECTED")
 if e.get("source") not in ("binance","okx"):
  raise RuntimeError("UNRECOGNIZED_EXCHANGE")
 leaders=original_ten(e)
 ts=timestamp(e["collected_utc"])
 btc=e.get("coins",{}).get("BTCUSDT",{}).get("1d",[])
 if not btc:
  btc=e.get("coins",{}).get("BTC-USDT",{}).get("1d",[])
 btc=sorted((x for x in btc if int(x["close_ts"])<=int(ts.timestamp()*1000)),
            key=lambda x:int(x["ts"]))
 btc_cutoff=int(ts.timestamp()*1000)
 btc_numeric=diagnostics.bars_of(btc,btc_cutoff)
 eth_symbol="ETHUSDT" if e["source"]=="binance" else "ETH-USDT"
 eth_source=e.get("coins",{}).get(eth_symbol,{}).get("1d",[])
 eth_numeric=diagnostics.bars_of(eth_source,btc_cutoff)
 season=diagnostics.market_season(btc_numeric,eth_numeric)
 for x in leaders:
  sym=x["symbol"]
  daily=e.get("original_top10_daily",{}).get(sym) or e.get("coins",{}).get(sym,{}).get("1d",[])
  hard=diagnostics.hard_gates_original_ten(sym,daily,btc_numeric,btc_cutoff,season)
  x["hard_gate"]=hard
 last=f(btc[-1]["close"]) if btc else None
 btc7=pct(btc[-1]["close"],btc[-8]["close"]) if len(btc)>=8 else None
 pool=None
 if paper is not None:
  if paper.get("schema")!="bitlanglang-paper-C-P2-P8-v1" or paper.get("mode")!="PAPER_NO_ORDERS":
   raise RuntimeError("NOT_VERIFIED_CONTINUOUS_WATCHLIST")
  pool={"latest_completed_daily_utc":paper.get("latest_daily_day"),
        "qualified_historical_leaders":sorted(paper.get("watchlist",{})),
        "paper_open_position":paper.get("position",{}).get("symbol") if paper.get("position") else None}
 return {"version":VERSION,"source":SOURCE,"collected_utc":e["collected_utc"],
         "source_exchange":e["source"],"original_rolling_top10":leaders,
         "BTC_last_closed_price":last,"BTC_latest_7_daily_pct":btc7,
         "future_mark_verified_count":len(e.get("futures_marks",{})),
         "continuous_leader_watchlist":pool,
         "market_spring_summer":season["stage"],
         "market_new_long_permission":season["new_long_permission"],
         "market_season_evidence":season,
         "entry_signal":"NO_CONFIRMED_NEW_ENTRY",
         "why_no_entry":("市场非春夏，原始MD禁止新开山寨多头；不是因为未核对龙头三硬指标" if not season["new_long_permission"] else
                          "可计算三硬指标；仍须等待三大位置中一个以及5分钟确认、Mark止损和双阻力平均3R"),
         "research_proxy_warning":"14d/3x diagnostic is not proof of box, first wave, relative strength, post-breakout retest or 1st/2nd pullback",
         "ranking_basis":"current rolling 24h original hot gainers; NOT the historical P2 UTC-close-to-close leaderboard"}

def render(o):
 now=timestamp(o["collected_utc"]).astimezone(dt.timezone(dt.timedelta(hours=8)))
 s=o["market_season_evidence"]
 m=s["metrics"]
 stage=s["stage"]
 if stage=="SPRING_SUMMER_RESEARCH_PROXY":
  headline="**春夏研究代理通过；仍需山寨涨后持续性与具体买点确认。**"
 elif stage=="WINTER_DEFENSIVE_PROXY":
  headline="**冬季防守倾向｜不新开山寨多头。**"
 elif stage=="AUTUMN_COOLING_OR_WINTER_TRANSITION":
  headline="**当前不处于春夏｜偏秋季降温、警惕转冬，禁止新开山寨多头。**"
 else:
  headline="**春夏条件未通过｜防守，不新开山寨多头。**"
 lines=[f"# Bit浪浪山寨行情日报｜{now:%Y-%m-%d}","",
        f"**原策略：** \`{SOURCE}\` ｜**行情：** {now:%Y-%m-%d %H:%M} 北京时间｜{o['source_exchange']}滚动24小时榜单",
        "",
        "## 一、看温度：BTC与山寨市场四季","",
        headline,
        s["stage_interpretation"],
        f"BTC最近完整日K收盘：{txt(m.get('BTC_last_close'),2,False)} USDT；7日 {txt(m.get('BTC_7d_pct'))}%；30日 {txt(m.get('BTC_30d_pct'))}%；60日 {txt(m.get('BTC_60d_pct'))}%；距90日最高点 {txt(m.get('BTC_from_90d_high_pct'))}%。",
        f"20日均价 {txt(m.get('BTC_20d_mean'),2,False)}，60日均价 {txt(m.get('BTC_60d_mean'),2,False)}；BTC低于20日均价：{'是' if m.get('BTC_below_20d_mean') else '否'}；ETH近7日 {txt(m.get('ETH_7d_pct'))}%。",
        f"冻结P2的BTC 14日突破/近期强势代理：**{'通过' if s['P2_btc_wave_pass'] else '未通过'}**；最近可证突破波日期：{s.get('btc_wave_date') or '最近30日无'}。",
        "**原文边界：** 四季属于BTC趋势与山寨持续性共同判断，上述均值及波段是已经回测的研究代理，原MD没有规定用某条均线机械区分秋冬。非春夏的交易结论是明确的，秋季和冬季细分仍是有条件的解释。","",
        "## 二、选龙头：原始热度／涨幅榜前十（BTC/ETH除外）","",
        "**三大硬指标逐项作出判断；币种结构与市场开仓许可分开。**",
        "",
        "| 排名 | 币种 | 24h涨幅 | ①盘整+上方空间 | ②BTC首波放量 | ③BTC回调抗跌 | 本轮判断 |",
        "|---:|---|---:|---|---|---|---|"]
 def badge(z):
  return {"PASS":"通过","FAIL":"不通过","INSUFFICIENT":"数据不足"}.get(z,"数据异常")
 for x in o["original_rolling_top10"]:
  h=x["hard_gate"]
  state=("证据不足" if "INSUFFICIENT" in (h["hard1_structure"],h["hard2_wave"],h["hard3_anti_drop"]) else
         ("三项达研究代理，**市场不许开仓**" if h.get("three_hard_gates_individually_pass") else "未过三项硬指标"))
  if o["market_new_long_permission"] and h.get("three_hard_gates_individually_pass"):
   state="三项代理通过，等具体买点"
  lines.append(f"| {x['rank']} | {x['symbol']} | {txt(x['rolling_24h_gain_pct'])}% | {badge(h['hard1_structure'])} | {badge(h['hard2_wave'])} | {badge(h['hard3_anti_drop'])} | {state} |")
 lines+=["","### 三项硬指标的证据（原榜逐币核验）",""]
 for x in o["original_rolling_top10"]:
  h=x["hard_gate"]
  if h["hard1_structure"]=="INSUFFICIENT":
   lines.append(f"- **{x['symbol']}**：完整日K {h['complete_daily_count']}根，历史不足或与BTC未对齐；三项不能冒充通过。")
   continue
  box=h.get("hard1_box")
  top=h.get("hard1_overhead") or {}
  wave=h.get("hard2_evidence") or {}
  box_reason=(f"约{box['box_days']}日历史箱体、宽{box['box_width_pct']:.2f}%、突破于{box['breakout_day_utc']}" if box else "近60日未检出合格两周盘整后突破")
  room=("90日内无已确认上方压力" if top.get("no_overhead_within_90d") else
        f"距最近已确认上方压力{txt(top.get('upside_distance_pct'))}%")
  s2=(f"BTC首波{wave.get('wave_date')}，山寨上涨日最大量比{wave.get('strongest_alt_volume_ratio') or 0:.2f}×"
      if wave.get("wave_date") else "BTC最近30日未检出满足研究代理的第一波突破")
  anti=f"BTC回落日{h['hard3_btc_down_days']}个，相对收益中位数{txt(h['hard3_median_alt_minus_BTC_pct'])}个百分点"
  lines.append(f"- **{x['symbol']}**：①{box_reason}；{room}；②{s2}；③{anti}。**结论：{'、'.join(h['reasons'])}。**")
 lines.append("")
 lines+=["","**绝不用第11名以后递补原榜前十。** 原榜币种即使没有90根日K，也保留榜单位置，数据不足时不把它当已经确认的龙头。",
         "筛选三项**必须同时成立**：①日线至少两周盘整且上方空间；②BTC/ETH第一波启动时跟随放量；③BTC回调时抗跌。上述通过/不通过由P2冻结的量化研究代理实算，其中35%箱体宽度、8%上方距离、1.2×首波量能、近14日抗跌统计**不是原作者明文规定的门槛**。新开仓另受市场四季与具体5分钟买点限制。","",
         "## 三、持续观察池（4—8币）",""]
 pool=o["continuous_leader_watchlist"]
 if pool is None:
  lines.append("**本轮未取得可核验的跨日观察池状态**。不能将当日上涨前十机械等同于已经入池的龙头，也不能把榜单消失视为观察池自动失效。")
 else:
  lines.append(f"已验证观察池（UTC已完成日K：{pool['latest_completed_daily_utc']}）："+
               (", ".join(pool["qualified_historical_leaders"]) or "空")+
               f"。当前模拟持仓：{pool['paper_open_position'] or '无'}。")
 lines+=["","## 四、定位置：原文仅有三个顺势买点","",
         "| 买点 | 原文严格要求 | 当前证据／动作 |",
         "|---|---|---|",
         "| **买点1·启动位** | 至少14日盘整、放量≥前7日均量3倍突破；**突破后回踩距离箱顶3%以内，或跌回箱体内，再确认企稳** | 部分币有量价突破线索，但未证实后续回踩和企稳，**不得追涨** |",
         "| **买点2·小分歧** | 龙头第一或第二次较小回调，在低点企稳；**第三次禁止** | 一次快照无法证实分歧编号，**不得臆断第1或第2次** |",
         "| **买点3·二波位** | 大分歧形成新箱体，第二次冲顶失败，回踩箱体下方1/3不破前低 | 双冲失败及新箱体未完整确认 |",
         "",
         "## 五、5分钟进场、止损、杠杆与止盈","",
         "必须为 **局部5m低点 → 连续3根5m不破该低点 → 另一根阳线收盘突破前一根高点**。任何提前入场或只有单根阳线都不算确认。",
         f"已核验合约标记价格记录：{o['future_mark_verified_count']}。没有完成三项龙头门槛、三类买点之一、当时5m完整确认和合约Mark证据，**不推算具体开仓价、止损价或目标价**。",
         "当确实出现完整入场：止损在5m转折低点下0.5%—1%，触发依据**合约Mark Price**；山寨杠杆=min(10%/止损距离,5倍)；两档止盈参考已存在的历史阻力、平均盈亏比≥3:1；到第一档平50%、剩余止损移动到保本。","",
         "## 六、三分资金与纪律（原MD）","",
         "总资金分三份，一份作唯一的合约保证金，另两份保存在现货／冷钱包；**同时只做一笔、只做山寨龙头多头**。每次盈亏后从外部补亏或将盈利划出，**仅总资金翻倍时提高单份资金档位**，不按每笔自动复利。",
         "原文高难度接针另需实体支撑、第一波、上方目标空间三条件，本日报不把一般插针当买点。杠杆、流动性和跳空可能导致损失超出计划止损。","",
         "## 七、今日执行结论与证据边界","",
         "**NO NEW LONG｜'+("非春夏：原文禁止新开山寨多仓。" if not o["market_new_long_permission"] else "当前尚无全部确认的5分钟开仓条件。")+'** 看龙头三硬指标结果不等于允许追涨。",
         "- 原文不提供“3%—15%小分歧波段”或“连续2日新高”等统一识别数值，此类P4/P5研究假设不进入日报硬规则。",
         "- 这是采集时的**滚动24小时**涨幅榜；冻结历史P2研究使用UTC完整日K收盘到收盘的榜单，两者不可谎称一致。",
         "- 春夏已按冻结P2条件做明确交易许可判断，三项硬指标也逐币输出通过/失败；原文未量化的具体分歧次数和买点仍不伪造。",
         f"> 来源：{o['source_exchange']}真实行情采集｜{o['collected_utc']}｜策略：{SOURCE}｜仅研究／未下达实盘订单。",""]
 return "\n".join(lines)

def main():
 p=argparse.ArgumentParser()
 p.add_argument("--evidence",default="bitlanglang/evidence.json")
 p.add_argument("--paper-state",default=None)
 p.add_argument("--output",default="bitlanglang/original_strategy_daily.md")
 p.add_argument("--json-output",default="bitlanglang/original_strategy_daily.json")
 a=p.parse_args()
 evidence=json.loads(pathlib.Path(a.evidence).read_text(encoding="utf8"))
 state=json.loads(pathlib.Path(a.paper_state).read_text(encoding="utf8")) if a.paper_state and pathlib.Path(a.paper_state).exists() else None
 result=make(evidence,state)
 pathlib.Path(a.output).write_text(render(result),encoding="utf8")
 pathlib.Path(a.json_output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
 print("BITLANGLANG_ORIGINAL_MD_DAILY_ACCEPTED",len(result["original_rolling_top10"]),result["entry_signal"])

if __name__=="__main__":main()
