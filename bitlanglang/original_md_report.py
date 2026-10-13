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

SOURCE="Bit浪浪4000万交易系统核心逻辑拆解_完整版(2).md"
VERSION="original-md-strict-daily-v1"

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
  history=sorted((x for x in e.get("coins",{}).get(sym,{}).get("1d",[])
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
         "market_spring_summer":"UNCONFIRMED",
         "entry_signal":"NO_CONFIRMED_NEW_ENTRY",
         "why_no_entry":"Market season + all 3 leader hard gates + exact 5m + Mark stop + >=3R targets NOT jointly proven by this snapshot",
         "research_proxy_warning":"14d/3x diagnostic is not proof of box, first wave, relative strength, post-breakout retest or 1st/2nd pullback",
         "ranking_basis":"current rolling 24h original hot gainers; NOT the historical P2 UTC-close-to-close leaderboard"}

def render(o):
 now=timestamp(o["collected_utc"]).astimezone(dt.timezone(dt.timedelta(hours=8)))
 lines=[f"# Bit浪浪山寨行情日报｜{now:%Y-%m-%d}","",
        f"**原策略：** `{SOURCE}` ｜**行情：** {now:%Y-%m-%d %H:%M} 北京时间｜{o['source_exchange']}滚动24小时榜单",
        "",
        "## 一、看温度：BTC与山寨市场四季","",
        "**春夏尚未确认，不产生新开仓指令。** 原文只有春夏主升浪才是主要赚钱阶段；秋季减少操作，冬季休息。不能仅用均线或单日BTC涨跌来冒充四季判断。",
        f"BTC最近完整日K收盘：{txt(o['BTC_last_closed_price'],2,False)} USDT；过去7根完整日K变化：{txt(o['BTC_latest_7_daily_pct'])}%。",
        "原文须观察BTC突破盘整区、山寨上涨后能否站住、假突破和补涨轮动是否增多。上述完整趋势结构本次尚未获共同确认。","",
        "## 二、选龙头：原始热度／涨幅榜前十（BTC/ETH除外）","",
        "| 原榜排名 | 币种 | 采集时24h涨幅 | 14日箱体/成交量已见证据 | 龙头资格 |",
        "|---:|---|---:|---|---|"]
 for x in o["original_rolling_top10"]:
  if not x["has_90_complete_daily"]:
   stat="90根完整日K不足／不具备三项完整筛选证据"
  else:
   ratio=txt(x["daily_volume_vs_previous_7d"],2,False)+"倍"
   stat=(f"日K量比{ratio}；"+
         ("当日收盘突破14日参考高点" if x["today_3x_box_breakout_diagnostic_only"] else
          "当日未同时满足突破高点且量比≥3"))
  lines.append(f"| {x['rank']} | {x['symbol']} | {txt(x['rolling_24h_gain_pct'])}% | {stat} | **待三项门槛确认** |")
 lines+=["","**绝不用第11名以后递补原榜前十。** 原榜币种即使没有90根日K，也保留榜单位置，数据不足时不把它当已经确认的龙头。",
         "筛选的三项**必须同时成立**：①不少于约两周箱体、上方历史压力位有足够空间；②跟随BTC/ETH第一波放量上涨；③BTC回调时明显抗跌。数字只作原文局部证据，不是独立的买入规则。","",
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
         "**NO TRADE｜暂无符合原文全部必要条件的新开仓信号。** 不能因RSR/OSMO等进入涨幅榜就追高。",
         "- 原文不提供“3%—15%小分歧波段”或“连续2日新高”等统一识别数值，此类P4/P5研究假设不进入日报硬规则。",
         "- 这是采集时的**滚动24小时**涨幅榜；冻结历史P2研究使用UTC完整日K收盘到收盘的榜单，两者不可谎称一致。",
         "- 春夏、三项龙头硬指标和分歧/箱体判断存在原文未定量的结构部分。证据未齐时，只输出**待确认**，不捏造信号。",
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
