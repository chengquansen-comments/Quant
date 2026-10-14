#!/usr/bin/env python3
"""Versioned, deterministic structural pattern rules. All thresholds are explicit research parameters."""
import json, pathlib, statistics as stats, datetime as dt
P=pathlib.Path(__file__).parent
D=json.loads((P/"evidence.json").read_text())
def v(x,k):return float(x[k])
def ret(a,b):return a/b-1 if b else 0
def pivots(a,kind,span=2):
 key="high" if kind=="H" else "low";cmp=max if kind=="H" else min
 return [(i,v(a[i],key)) for i in range(span,len(a)-span) if v(a[i],key)==cmp(v(x,key) for x in a[i-span:i+span+1])]
def box(a,end):
 # >=14 full daily bars, excluding end bar; volatility/range limits are configurable research choices
 if end<14:return None
 b=a[end-14:end];hi=max(v(x,"high") for x in b);lo=min(v(x,"low") for x in b)
 width=ret(hi,lo)
 return {"low":lo,"high":hi,"width":width,"start":end-14,"end":end-1,"consolidated":width<=0.35}
def breakout(a,i,b):
 if not b:return False
 vols=[v(x,"volume") for x in a[i-7:i]]
 if len(vols)!=7 or not all(x>=0 for x in vols):return False
 avg=sum(vols)/7
 return avg>0 and v(a[i],"close")>b["high"] and v(a[i],"volume")>=3*avg
def btc_wave(btc):
 # confirmed wave: first break of previous 14-day high with 7d return positive
 for i in range(len(btc)-2,max(15,len(btc)-36),-1):
  hi=max(v(x,"high") for x in btc[i-14:i])
  if v(btc[i],"close")>hi and ret(v(btc[i],"close"),v(btc[i-7],"close"))>0:
   return i
 return None
def anti_drop(a,btc):
 # same-index daily bars, require 3 BTC pullback days in last 14; relative median >=0
 diffs=[]
 for i in range(max(1,len(btc)-14),len(btc)):
  if v(btc[i],"close")<v(btc[i-1],"close"):
   diffs.append(ret(v(a[i],"close"),v(a[i-1],"close"))-ret(v(btc[i],"close"),v(btc[i-1],"close")))
 return (stats.median(diffs)>=0 if len(diffs)>=3 else False),len(diffs)
def five_turn(m):
 # Original has FIVE candles: local low, THREE subsequent confirming candles,
 # THEN a separate bullish breakout closing above prior high.
 if len(m)<7:return None
 low=v(m[-5],"low")
 if low>min(v(x,"low") for x in m[-7:-5]):return None
 if all(v(x,"low")>=low for x in m[-4:-1]) and v(m[-1],"close")>v(m[-1],"open") and v(m[-1],"close")>v(m[-2],"high"):
  return {"low":low,"entry":v(m[-1],"close"),"ts":m[-1]["ts"]}
 return None

def divergence(a):
 # price makes lower low, volume-normalized momentum (3-bar rate) makes higher low; confirmed swing pivots
 ps=pivots(a,"L",2)
 if len(ps)<2:return False
 (i,lo),(j,low)=ps[-2:]
 if i<3 or j<3:return False
 mom=lambda k:ret(v(a[k],"close"),v(a[k-3],"close"))
 return low<lo and mom(j)>mom(i)
def small_pullback(a):
 # Original 买点二 is 小分歧 (first/second pullback), NOT RSI bullish divergence.
 # A research proxy: confirmed local lows 3%-15% below post-breakout high,
 # with the latest pivot inside five complete sessions and a positive recovery close.
 n=len(a);start=None
 for i in range(max(14,n-45),n-4):
  bx=box(a,i)
  if bx and bx["consolidated"] and breakout(a,i,bx):
   start=i;break
 if start is None:return False
 lows=pivots(a,"L",2)
 events=[]
 for k,price in lows:
  if k<=start+1:continue
  peak=max(v(x,"high") for x in a[start:k])
  decline=ret(peak,price)
  if .03<=decline<=.15:
   events.append((k,price))
 if not 1<=len(events)<=2:return False
 k,low=events[-1]
 return k>=n-6 and v(a[-1],"close")>v(a[-2],"close") and v(a[-1],"close")>low

def wave_two(a):
 # two separate rejected tests of resistance; subsequent retrace into bottom third without breaking prior swing low
 ph=pivots(a,"H",2);pl=pivots(a,"L",2)
 if len(ph)<2 or len(pl)<2:return False
 (i,h1),(j,h2)=ph[-2:]
 if not(i<j<len(a)-2) or abs(ret(h2,h1))>0.03:return False
 lows=[(k,l) for k,l in pl if k>j]
 if not lows:return False
 k,l=lows[-1];base=min(v(x,"low") for x in a[max(0,i-14):i+1])
 ceiling=max(h1,h2)
 return l>=base and l<=base+(ceiling-base)/3 and v(a[-1],"close")>v(a[-2],"close")
def make():
 if D.get("status")!="COLLECTED":raise SystemExit("No real OHLCV")
 coins=D["coins"];btc=next(s for s in coins if s.startswith("BTC"));bd=coins[btc]["1d"]
 first=btc_wave(bd);out={"version":"v2.0-structural-proxy","source":D["source"],"collected_utc":D["collected_utc"],"btc_wave_index":first,"status":"NO_TRADE","signals":[],"checks":[],"parameters":{"box_days":14,"max_box_width":0.35,"breakout_volume_multiple":3,"retest_tolerance":0.03,"resistance_test_tolerance":0.03,"pivot_span":2,"btc_relative_median_min":0,"max_alt_leverage":5,"min_avg_rr":3}}
 for s,raw in coins.items():
  if s.startswith(("BTC","ETH")):continue
  a=raw["1d"];m=raw["5m"];n=len(a);b=box(a,n-1)
  ant,cnt=anti_drop(a,bd)
  wave=first is not None and first<len(a) and v(a[first],"close")>v(a[first-1],"close") and v(a[first],"volume")>stats.mean(v(x,"volume") for x in a[first-7:first])
  # Find a confirmed breakout and a subsequent completed daily retest, within recent 20d.
  initial=False;ev=None
  for i in range(max(14,n-20),n-1):
   bx=box(a,i)
   if bx and bx["consolidated"] and breakout(a,i,bx):
    for j in range(i+1,min(i+9,n)):
     if v(a[j],"low")<bx["high"]*0.97:break
     if v(a[j],"low")<=bx["high"]*1.03:
      if v(a[j],"close")>=bx["high"]*0.97 and j>=n-4:
       initial=True;ev={"breakout_index":i,"retest_index":j,"box_high":bx["high"]}
      break
   if initial:break
  div=small_pullback(a);second=wave_two(a);turn=five_turn(m)
  # Historical OHLCV cannot establish two realistic TP targets or futures mark-price stop.
  reasons=[]
  if not b or not b["consolidated"]:reasons.append("未满足14日低波动箱体代理")
  if not wave:reasons.append("未确认BTC首波同步放量")
  if not ant:reasons.append("BTC回调相对强度不足或样本不足")
  if not(initial or div or second):reasons.append("三类买点结构均未触发")
  if not m:reasons.append("未通过日线门槛或5m证据不足：按规则不产生5m确认")
  elif not turn:reasons.append("最新5m未确认拐点")
  reasons.append("两档止盈与合约标记价未确认，禁止自动开仓")
  out["checks"].append({"symbol":s,"box":b,"btc_first_wave":wave,"anti_drop":ant,"btc_pullback_samples":cnt,"buy1_breakout_retest":initial,"buy1_evidence":ev,"buy2_small_pullback_proxy":div,"buy3_second_wave_proxy":second,"five_min_turn":turn,"eligible":False,"reasons":reasons})
 (P/"signals.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
 with (P/"daily_report.md").open("a",encoding="utf8") as h:
  h.write("\n## 六、结构化交易信号引擎 v2.0\n\n")
  h.write("以下为可复核的**量化代理规则**，非原作者对主观形态的唯一解释。买点二是**小分歧（第一/第二次回踩）**，不是指标背离。所有信号须通过风险门控。\n\n")
  h.write("| 币种 | 14日箱体 | BTC首波同步 | 抗跌 | 买点1 | 小分歧代理 | 二波代理 | 5m拐点 | 交易 |\n|---|---|---|---|---|---|---|---|---|\n")
  for x in out["checks"]:
   yn=lambda z:"✓" if z else "—"
   h.write(f"| {x['symbol']} | {yn(x['box'] and x['box']['consolidated'])} | {yn(x['btc_first_wave'])} | {yn(x['anti_drop'])} | {yn(x['buy1_breakout_retest'])} | {yn(x['buy2_small_pullback_proxy'])} | {yn(x['buy3_second_wave_proxy'])} | {yn(x['five_min_turn'])} | 禁止开仓 |\n")
  h.write("\n**结构层仅为候选筛查**；最终是否输出条件计划，以紧随其后的v3.1风险门控为准。\n")
 print("STRUCTURAL_RULES",len(out["checks"]),"NO_TRADE", "btc_wave",first)
if __name__=="__main__":make()
