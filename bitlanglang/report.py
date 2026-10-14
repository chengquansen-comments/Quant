#!/usr/bin/env python3
"""Evidence-first daily report. Signals are conservative, not a trading execution engine."""
import json, datetime as dt, pathlib, statistics as st, math
P=pathlib.Path(__file__).parent
data=json.loads((P/"evidence.json").read_text(encoding="utf8"))
now=dt.datetime.fromisoformat(data["collected_utc"])
def num(x):return float(x)
def pct(x,y):return (x/y-1)*100 if y else float("nan")
def tablebar(r):return {k:num(r[k]) for k in ("open","high","low","close","volume")}
def candles(sym,tf):return [tablebar(x) for x in data["coins"][sym][tf]]
def ratio(a,b):return a/b if b else float("nan")
def check():
 if data["status"]!="COLLECTED":raise RuntimeError("SOURCE_UNAVAILABLE")
 if len(data["top10"])!=10 or len(data["coins"])!=12:raise RuntimeError("symbol coverage failed")
 for s,v in data["coins"].items():
  for tf,n,step in (("1d",90,86400000),("5m",50,300000)):
   a=v[tf]
   # Only qualified alts may have 5m data; missing 5m is the correct,
   # explicitly documented state for BTC/ETH and rejected candidates.
   if tf=="5m" and not a:continue
   if len(a)<n:raise RuntimeError(f"{s} {tf}: insufficient bars")
   for i,r in enumerate(a):
    o,h,l,c,vol=(num(r[k]) for k in ("open","high","low","close","volume"))
    if not (0<l<=min(o,c)<=max(o,c)<=h and vol>=0 and r["close_ts"]<int(now.timestamp()*1000)):raise RuntimeError(f"{s} {tf}: invalid OHLCV")
    if i and r["ts"]-a[i-1]["ts"]!=step:raise RuntimeError(f"{s} {tf}: gaps")
check()
symbols=list(data["coins"])
btc=symbols[0] if symbols[0].startswith("BTC") else next(s for s in symbols if s.startswith("BTC"))
bd=candles(btc,"1d")
bc=[r["close"] for r in bd]
b7=pct(bc[-1],bc[-8]);b20=st.mean(bc[-20:]);b60=st.mean(bc[-60:])
# Evidence windows: last 14 closed days and BTC pullback windows.
def btc_drawdown_windows():
 out=[]
 for i in range(8,len(bd)-2):
  peak=max(bd[j]["high"] for j in range(i-7,i))
  if bd[i]["close"]<bd[i-1]["close"] and bd[i]["close"]<peak:
   out.append(i)
 return out[-7:]
pull=btc_drawdown_windows()
def analyze(sym):
 a=candles(sym,"1d");m=candles(sym,"5m")
 close=[r["close"] for r in a]
 # Fixed, disclosed *diagnostic* definition, not a replacement for manual pattern confirmation.
 base=a[-16:-2];last=a[-1]
 ceiling=max(r["high"] for r in base);floor=min(r["low"] for r in base)
 width=pct(ceiling,floor)
 avgvol=st.mean(r["volume"] for r in a[-8:-1])
 volume=ratio(last["volume"],avgvol)
 breakout=last["close"]>ceiling and volume>=3
 # Measure relative performance on aligned BTC down days.
 rs=[]
 for i in pull:
  if i<len(a):
   br=pct(bd[i]["close"],bd[i-1]["close"])
   ar=pct(a[i]["close"],a[i-1]["close"])
   rs.append(ar-br)
 resistance=st.median(rs) if len(rs)>=3 else None
 # Last 5m turning point: last 3 bars have lows above candidate low, latest bullish and closes above preceding high.
 turn=None
 if len(m)>=5:
  for k in range(len(m)-4,len(m)-1):
   if k+3>=len(m):continue
   lo=m[k]["low"]
   if all(m[j]["low"]>=lo for j in range(k+1,k+4)) and m[k+3]["close"]>m[k+3]["open"] and m[k+3]["close"]>m[k+2]["high"]:
    turn={"low":lo,"close":m[k+3]["close"],"time_index":k+3}
 return dict(symbol=sym,five_min_fetched=bool(m),base_low=floor,base_high=ceiling,width=width,vol=volume,breakout=breakout,
             rs=resistance,turn=turn,seven=pct(close[-1],close[-8]),last=last["close"],
             pull_count=len(rs))
rows=[analyze(s) for s in symbols if not s.startswith(("BTC","ETH"))]
tops={t.get("symbol",t.get("instId")):t for t in data["top10"]}
def gain(t):
 if "priceChangePercent" in t:return float(t["priceChangePercent"])
 return pct(float(t["last"]),float(t["open24h"]))
lines=[f"# Bit浪浪交易日报｜{(now+dt.timedelta(hours=8)):%Y-%m-%d}", "",
 f"> 采集时间（北京时间）：{(now+dt.timedelta(hours=8)):%Y-%m-%d %H:%M:%S}｜交易所：{data['source']}｜12币种｜严格使用已收盘K线",
 "", "## 一、今日结论", "",
 "**开仓指令：无。** 不是认定所有币种弱势，而是尚无能够同时通过原策略全部人工形态条件与自动证据门槛的信号。",
 f"BTC完整日K：{bc[-1]:.2f} USDT；7日 {b7:+.2f}%；20日均价 {b20:.2f}；60日均价 {b60:.2f}。",
 "**市场温度：春/夏未证实。** 该结论是证据等级，不是对行情必然下跌的预测。",
 "", "## 二、涨幅前十与量价筛查", "",
 "| 币种 | 24h涨幅 | 完整日K近7日 | 日K量比 | 前14日区间上沿 | 最新收盘突破且≥3倍量 | BTC回撤相对强度* | 5m拐点候选 |",
 "|---|---:|---:|---:|---:|---|---:|---|"]
for r in rows:
 t=tops[r["symbol"]]
 rs_text = ('%+.2fpct' % r['rs']) if r['rs'] is not None else '样本不足'
 lines.append(f"| {r['symbol']} | {gain(t):+.2f}% | {r['seven']:+.2f}% | {r['vol']:.2f}× | {r['base_high']:.8g} | {'是' if r['breakout'] else '否'} | {rs_text} | {'有（待结合买点）' if r['turn'] else ('无' if r['five_min_fetched'] else '未采集（门槛未过）')} |")
lines+=["", "*回撤相对强度：最近7个BTC回落日，币种当日收益减BTC当日收益的中位数；仅作辅助证据，不等同于原MD的抗跌性确认。14日区间上沿为诊断性代理，不能代替人工确认箱体与上方压力。", "",
 "## 三、原策略逐项证据", "",
 "| 原MD条件 | 本轮自动检查 | 最终判定 |","|---|---|---|",
 "| 至少两周盘整、上方压力空间 | 已计算历史14日价格区间及上沿；盘整形态和更远压力未由原MD量化 | 待人工形态确认 |",
 "| 随BTC第一波上涨、放量 | 已计算量比；第一波起止需要按BTC结构确认 | 待确认 |",
 "| BTC回调时抗跌 | 已计算同期相对强度代理 | 待确认 |",
 "| 买点一：≥3倍放量突破、回踩箱顶≤3% | 已检查最近完整日K对前14日区间上沿的放量突破；尚需事件级回踩证据 | 待确认 |",
 "| 买点二：第一/第二次小背离 | 原MD未给出背离指标、摆动点和时间级别的唯一计算定义 | 待确认 |",
 "| 买点三：二波双失败后回踩 | 需要人工确认关键箱体与两次失败的摆动结构 | 待确认 |",
 "| 5分钟三根不破低、阳线破前高 | 仅对春夏许可与三项日线硬门槛全部通过的山寨采集，未过者**不请求5分钟行情** | 仅辅助 |",
 "| 止损、≤5倍杠杆、平均盈亏比≥3 | 没有合格入场事件及可靠双止盈目标，不虚构报价 | 暂不适用 |",
 "", "## 四、观察重点（非开仓名单）", ""]
for r in sorted(rows,key=lambda x:(x["breakout"],x["vol"]),reverse=True)[:5]:
 lines.append(f"- **{r['symbol']}**：近7日 {r['seven']:+.2f}%，日K量比 {r['vol']:.2f}×，区间上沿 {r['base_high']:.8g}；{'已出现诊断性放量突破，需等待箱体/回踩核实' if r['breakout'] else '未满足诊断性放量突破'}。")
selection=data.get("selection",{})
lines += ["", "## 原始涨幅榜与历史数据筛选说明", "", "原始涨幅前十："+(", ".join(selection.get("original_top10",[]) or [t.get("symbol",t.get("instId")) for t in data["top10"]]))+"。", "满足历史覆盖并进入分析："+(", ".join(selection.get("eligible_top10",[]) or [t.get("symbol",t.get("instId")) for t in data["top10"]]))+"。", "缺历史数据而排除："+(", ".join(selection.get("excluded",[])) or "无")+"。", "注意：递补币种**只供观察，不视为原始前十龙头**。"]
lines+=["","## 五、风控与数据边界","",
 "- 没有全部通过的龙头与买点，不输出入场价、止损价、杠杆、止盈点。不得把候选拐点当成可交易信号。",
 "- 若后续人工确认入场：止损参考拐点低点下方0.5%–1%，山寨杠杆不高于min(10%/止损距离,5×)，两档止盈平均盈亏比至少3:1；首档止盈减半、余仓止损抬至成本；同时只持一笔。",
 "- 本报告使用**现货**K线，不是合约标记价格；不能直接当作合约下单参数。",
 f"- 来源：{data['source']}；原始JSON：evidence.json；12币种日K≥90根；5分钟K线仅在存在合格山寨时提取（并非对全部币种采集）；本次5分钟API调用数：{data.get('five_minute_collection',{}).get('five_minute_api_requests',0)}；采集时间 {data['collected_utc']}。",
 "- **验收口径：工程采集与代理形态规则已自动化，但独立历史walk-forward尚缺数据；最终风险决策见第七节。**", ""]
out=P/"daily_report.md";out.write_text("\n".join(lines),encoding="utf8")
print("REPORT_GENERATED",out,"coins",len(rows),"diagnostic_breakouts",sum(r["breakout"] for r in rows))
