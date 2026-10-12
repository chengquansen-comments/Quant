#!/usr/bin/env python3
"""Bit浪浪山寨币历史回测 v0.1 — fixed-universe research, NOT full market.
Strict: prior CLOSED daily signals -> next day 5m entry -> futures mark-price stop.
Known exclusions: complete historical exchange leaderboard and delisted symbols.
"""
from __future__ import annotations
import collections,csv,datetime as dt,hashlib,io,json,math,os,pathlib,statistics as st,time,urllib.request,urllib.error,zipfile
from concurrent.futures import ThreadPoolExecutor,as_completed

ROOT=pathlib.Path(__file__).parent
CACHE=ROOT/".cache_altcoins"
START=dt.date(2025,1,1)
END=dt.date(2026,9,30)
WARMUP=dt.date(2024,10,1)
ALT=("SOLUSDT","DOGEUSDT","XRPUSDT","ADAUSDT","LINKUSDT","AVAXUSDT",
     "DOTUSDT","LTCUSDT","UNIUSDT","AAVEUSDT","NEARUSDT","ATOMUSDT",
     "FILUSDT","ETCUSDT","BCHUSDT","XLMUSDT")
ALL=("BTCUSDT","ETHUSDT")+ALT
COST_BPS=20.0    # Total 2-side execution/fee cost on position NOTIONAL; no funding model
STOP_BUFFER=.0075
MAX_DAYS=20
MIN_AVG_R=3
MAX_WORKERS=12
def dayms(d):return int(dt.datetime.combine(d,dt.time(),dt.timezone.utc).timestamp()*1000)
def months(a,b):
 y,m=a.year,a.month
 while (y,m)<=(b.year,b.month):
  yield y,m
  y,m=(y+1,1) if m==12 else (y,m+1)
def url_for(market,kind,sym,tf,y,m):
 name=f"{sym}-{tf}-{y}-{m:02d}.zip"
 return f"https://data.binance.vision/data/{market}/monthly/{kind}/{sym}/{tf}/{name}"
def loadzip(market,kind,sym,tf,y,m):
 name=f"{market.replace('/','_')}_{kind}_{sym}_{tf}_{y}_{m:02d}.zip"
 cache=CACHE/name
 if cache.exists():
  raw=cache.read_bytes()
 else:
  url=url_for(market,kind,sym,tf,y,m)
  err=None
  for attempt in range(3):
   try:
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req,timeout=25) as response:raw=response.read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
     if not z.namelist():raise ValueError("ZIP empty")
    cache.parent.mkdir(parents=True,exist_ok=True)
    cache.write_bytes(raw)
    break
   except urllib.error.HTTPError as ex:
    # Official archive 403/404 is a permanent unavailable-contract/month,
    # not a transient network failure. Never retry or invent missing candles.
    if ex.code in (403,404):
     raise RuntimeError(f"ARCHIVE_CONFIRMED_ABSENT {market} {kind} {sym} {tf} {y}-{m:02d} HTTP{ex.code}") from ex
    err=ex
    time.sleep(min(2**attempt,4))
   except (urllib.error.URLError,TimeoutError,OSError,zipfile.BadZipFile,ValueError) as ex:
    err=ex
    time.sleep(min(2**attempt,4))
  else:raise RuntimeError(f"ARCHIVE_UNAVAILABLE {market} {kind} {sym} {tf} {y}-{m:02d}: {err}")
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   name=next(x for x in z.namelist() if x.endswith(".csv"))
   lines=list(csv.reader(io.TextIOWrapper(z.open(name),encoding="utf-8-sig")))
 except (zipfile.BadZipFile,StopIteration) as e:
  cache.unlink(missing_ok=True);raise RuntimeError(f"Corrupt ZIP: {cache}") from e
 records=[]
 for row in lines:
  if len(row)<6:continue
  try:
   stamp=int(row[0])
   if stamp>10**14:stamp//=1000 # Binance spot 2025+ microsecond convention
   op,hi,lo,cl,vol=(float(row[k]) for k in range(1,6))
   if not all(math.isfinite(x) for x in (op,hi,lo,cl,vol)):raise ValueError("nonfinite")
   if not(0<lo<=min(op,cl)<=max(op,cl)<=hi and vol>=0):raise ValueError("invalid OHLCV")
   records.append({"t":stamp,"o":op,"h":hi,"l":lo,"c":cl,"v":vol})
  except (ValueError,IndexError):continue # futures archives may contain a CSV header
 records.sort(key=lambda b:b["t"])
 step=86400000 if tf=="1d" else 300000
 if any(records[i]["t"]-records[i-1]["t"]!=step for i in range(1,len(records))):
  raise RuntimeError(f"ARCHIVE_HAS_GAPS {sym} {tf} {y}-{m}")
 return records
def daily_load():
 tasks=[(s,y,m) for s in ALL for y,m in months(WARMUP,END)]
 out=collections.defaultdict(list);errors=[]
 with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
  futures={pool.submit(loadzip,"spot","klines",s,"1d",y,m):(s,y,m) for s,y,m in tasks}
  for future in as_completed(futures):
   s,y,m=futures[future]
   try: out[s].extend(future.result())
   except Exception as e:errors.append(str(e))
 if errors:raise RuntimeError(f"FAIL_CLOSED: {len(errors)} monthly daily archives missing: "+str(errors[:8]))
 for s in ALL:
  x=sorted(out[s],key=lambda b:b["t"])
  x=[b for b in x if dayms(WARMUP)<=b["t"]<dayms(END+dt.timedelta(days=1))]
  if any(x[i]["t"]-x[i-1]["t"]!=86400000 for i in range(1,len(x))):
   raise RuntimeError(f"GAP_OR_DELTA_{s}")
  if len(x)<650:raise RuntimeError(f"INSUFFICIENT_DAILY_{s}_{len(x)}")
  out[s]=x
 print("DAILY_ARCHIVES_VERIFIED",len(tasks),len(ALL),len(out[ALL[0]]),flush=True)
 return out
def ret(a,b):return a/b-1 if b else 0
def btc_regime(a,i):
 if i<65:return False,None
 close=a[i]["c"];past=a[:i+1]
 wave=None
 for k in range(i-29,i+1):
  if a[k]["c"]>max(x["h"] for x in a[k-14:k]) and a[k]["c"]>a[k-7]["c"]:
   wave=k
 return (wave is not None and close>st.mean(x["c"] for x in a[i-19:i+1]) and close>a[i-7]["c"]),wave
def relative_strength(a,btc,i):
 rel=[]
 for k in range(i-13,i+1):
  if btc[k]["c"]<btc[k-1]["c"]:
   rel.append(ret(a[k]["c"],a[k-1]["c"])-ret(btc[k]["c"],btc[k-1]["c"]))
 return len(rel)>=3 and st.median(rel)>=0
def leader_first_wave(a,btc,w,i):
 if w is None:return False
 for k in range(max(14,w-3),min(i,w+5)+1):
  if a[k]["c"]>a[k-1]["c"] and a[k]["v"]>st.mean(x["v"] for x in a[k-7:k])*1.2:
   return True
 return False
def launch_points(a,i,volmult):
 points=[]
 for k in range(max(15,i-46),i):
  base=a[k-14:k];lo=min(x["l"] for x in base);hi=max(x["h"] for x in base)
  if hi/lo-1>.35:continue
  if a[k]["c"]>hi and a[k]["v"]>=volmult*st.mean(x["v"] for x in a[k-7:k]):
   points.append((k,hi,lo))
 return points
def three_setups(a,i):
 result=[]
 # Start: first retest within 8 complete sessions after >=3x daily volume
 for k,hi,lo in reversed(launch_points(a,i,3)):
  if not k<i<=k+8:continue
  if any(x["l"]<=hi*1.03 for x in a[k+1:i]):continue
  if hi*.97<=a[i]["l"]<=hi*1.03 and a[i]["c"]>=hi*.97:
   result.append(("BUY1_RETEST",k,hi,lo));break
 # Small pullbacks 1 or 2 since initial >=1.2x volume launch
 for k,hi,lo in reversed(launch_points(a,i,1.2)):
  if i-k<3 or i-k>35:continue
  peak=max(x["h"] for x in a[k:i+1])
  decline=1-a[i]["c"]/peak
  if not(.03<=decline<=.15):continue
  # Count completed drawdown episodes (3% under running peak, 2% recovery).
  episodes=0;peak_seen=a[k]["h"];below=False
  for x in a[k+1:i+1]:
   peak_seen=max(peak_seen,x["h"])
   dipped=x["c"]<peak_seen*.97
   if dipped and not below:episodes+=1;below=True
   elif below and x["c"]>=peak_seen*.98:below=False
  if 1<=episodes<=2 and a[i]["c"]>a[i-1]["c"]:
   result.append(("BUY2_PULLBACK",k,hi,lo));break
 # second failed high tests and lower-third retreat, conservative daily proxy
 window=a[max(0,i-19):i+1]
 ceiling=max(x["h"] for x in window)
 floor=min(x["l"] for x in window)
 if ceiling>floor and floor<=a[i]["c"]<=floor+(ceiling-floor)/3:
  tests=[j for j in range(2,len(window)-2) if window[j]["h"]>=ceiling*.97
         and window[j]["h"]>=window[j-1]["h"] and window[j]["h"]>=window[j+1]["h"]]
  if len(tests)>=2 and tests[-1]-tests[-2]>=2 and tests[-1]<len(window)-2:
   if a[i]["l"]>=floor and a[i]["c"]>a[i-1]["c"]:
    result.append(("BUY3_SECOND_WAVE",i-19,ceiling,floor))
 return result
def targets(a,i,entry,stop):
 highs=set()
 for k in range(2,i-1):
  h=a[k]["h"]
  if h>max(a[k-1]["h"],a[k-2]["h"]) and h>=max(a[k+1]["h"],a[k+2]["h"]) and h>entry*1.002:
   highs.add(round(h,10))
 options=sorted(highs)
 for j,first in enumerate(options):
  for second in options[j+1:]:
   if second/first-1<.01:continue
   r1=(first-entry)/(entry-stop);r2=(second-entry)/(entry-stop)
   if (r1+r2)/2>=MIN_AVG_R:return first,second,r1,r2
 return None
def intra(sym,day):
 y,m=day.year,day.month
 traded=loadzip("futures/um","klines",sym,"5m",y,m)
 marks=loadzip("futures/um","markPriceKlines",sym,"5m",y,m)
 bymark={x["t"]:x for x in marks}
 s=dayms(day);e=s+86400000
 xs=[x for x in traded if s<=x["t"]<e]
 if len(xs)!=288:raise RuntimeError(f"INTRADAY_INCOMPLETE_{sym}_{day}_{len(xs)}")
 if any(x["t"] not in bymark for x in xs):raise RuntimeError(f"MARK_MISSING_{sym}_{day}")
 return xs,bymark
def find_turn(xs,marks):
 for k in range(6,len(xs)-1):
  low=xs[k-4]["l"]
  if low>min(xs[k-6]["l"],xs[k-5]["l"]):continue
  if not all(xs[t]["l"]>=low for t in (k-3,k-2,k-1)):continue
  if xs[k]["c"]<=xs[k]["o"] or xs[k]["c"]<=xs[k-1]["h"]:continue
  nextbar=xs[k+1];reference=marks[nextbar["t"]]["o"]
  if abs(reference/nextbar["o"]-1)>.0075:continue
  stop=low*(1-STOP_BUFFER)
  if not .002<=1-stop/nextbar["o"]<=.10:continue
  return {"ts":nextbar["t"],"entry":nextbar["o"],"mark":reference,"low":low,"stop":stop}
 return None
def evaluate_entry(daily,btc,day,symbol):
 i=(day-WARMUP).days
 a=daily[symbol];b=daily["BTCUSDT"]
 if not (0<=i<len(a)-1):return [],{}
 if a[i]["t"]!=dayms(day) or b[i]["t"]!=dayms(day):raise RuntimeError("UNALIGNED_DAILY")
 pass_market,w=btc_regime(b,i)
 checks={"market_pass":pass_market,"first_wave":False,"relative":False,"setups":[]}
 if not pass_market:return [],checks
 checks["first_wave"]=leader_first_wave(a,b,w,i)
 checks["relative"]=relative_strength(a,b,i)
 checks["setups"]=three_setups(a,i)
 if not (checks["first_wave"] and checks["relative"] and checks["setups"]):return [],checks
 return checks["setups"],checks
def exit_trade(sym,entry,stop,tp1,tp2,limit_day,period_end):
 """Simulate from entry candle forward. Conservative STOP before TAKE-PROFIT in same 5m bar."""
 when=dt.datetime.fromtimestamp(entry["ts"]/1000,dt.timezone.utc).date()
 remaining=1.0
 realized=0.0
 first_done=False
 exit_events=[]
 marks_cache={}
 for offset in range(MAX_DAYS+1):
  day=when+dt.timedelta(days=offset)
  if day>period_end:break
  xs,mark=intra(sym,day)
  for x in xs:
   if x["t"]<entry["ts"]:continue
   mk=mark[x["t"]]
   mark_stop_hit=mk["l"]<=stop
   if mark_stop_hit:
    fill=min(stop,x["o"]) # gap-through stop: next tradable open assumption
    realized+=remaining*(fill/entry["entry"]-1)
    exit_events.append({"ts":x["t"],"what":"STOP_OR_BREAKEVEN","price":fill,"fraction":remaining})
    return realized,exit_events,True
   if not first_done and x["h"]>=tp1:
    realized+=.5*(tp1/entry["entry"]-1)
    exit_events.append({"ts":x["t"],"what":"TP1","price":tp1,"fraction":.5})
    remaining=.5;first_done=True;stop=max(stop,entry["entry"])
   if first_done and x["h"]>=tp2:
    realized+=remaining*(tp2/entry["entry"]-1)
    exit_events.append({"ts":x["t"],"what":"TP2","price":tp2,"fraction":remaining})
    return realized,exit_events,True
  if day==period_end or offset==MAX_DAYS:
   px=xs[-1]["c"];realized+=remaining*(px/entry["entry"]-1)
   exit_events.append({"ts":xs[-1]["t"],"what":"TIME_EXIT","price":px,"fraction":remaining})
   return realized,exit_events,True
 return realized,exit_events,False
def candidate_scan(daily,scan_start,scan_end):
 """Daily close-to-close top 10 *WITHIN predeclared fixed 16-coin universe*."""
 cnt=collections.Counter()
 candidates=[]
 coin_stats=collections.Counter()
 days=0
 for n in range((scan_end-scan_start).days+1):
  day=scan_start+dt.timedelta(days=n)
  i=(day-WARMUP).days
  if i<65 or i>=len(daily["BTCUSDT"])-1:continue
  days+=1
  ranked=sorted(ALT,key=lambda s:ret(daily[s][i]["c"],daily[s][i-1]["c"]),reverse=True)[:10]
  for rank,s in enumerate(ranked,1):
   cnt["ranked"]+=1
   setups,check=evaluate_entry(daily,None,day,s)
   if check.get("market_pass"):cnt["market"]+=1
   if check.get("first_wave"):cnt["first_wave"]+=1
   if check.get("relative"):cnt["relative"]+=1
   if check.get("setups"):cnt["daily_pattern"]+=1
   if check.get("market_pass") and check.get("first_wave") and check.get("relative") and setups:
    cnt["daily_all"]+=1
    for item in setups:
     candidates.append({"day":str(day),"symbol":s,"rank_within_fixed_universe":rank,
                        "pattern":item[0],"setup_index":item[1]})
     coin_stats[s]+=1
 return days,cnt,candidates,coin_stats
def run_period(daily,candidates,start,end,cap=1.0):
 """Walk forward: 1 open futures position; 1/3 NAV margin, capped 5x alt leverage.
    Futures P&L is settled to portfolio; no compounding of collateral beyond 1/3.
    """
 grouped=collections.defaultdict(list)
 for a in candidates:
  when=dt.date.fromisoformat(a["day"])
  if start<=when<=end:grouped[when].append(a)
 equity=cap;highwater=equity;maxdd=0;trades=[];skip=collections.Counter()
 busy_until=0
 for day in sorted(grouped):
  for p in sorted(grouped[day],key=lambda z:z["rank_within_fixed_universe"]):
   next_day=day+dt.timedelta(days=1)
   if next_day>end:continue
   if dayms(next_day)<busy_until:skip["already_in_trade"]+=1;continue
   s=p["symbol"];i=(day-WARMUP).days
   try:xs,mk=intra(s,next_day)
   except Exception as ex:
    skip["no_5m_trade_mark"]+=1
    if len(trades)<3:print("INTRA_REJECT",s,day,str(ex)[:100],flush=True)
    continue
   tr=find_turn(xs,mk)
   if tr is None:skip["no_confirmed_5m_turn"]+=1;continue
   tg=targets(daily[s],i,tr["entry"],tr["stop"])
   if tg is None:skip["two_historical_resistances_3r"]+=1;continue
   tp1,tp2,r1,r2=tg
   risk=1-tr["stop"]/tr["entry"]
   leverage=min(.1/risk,5.0)
   try:gross,exits,completed=exit_trade(s,tr,tr["stop"],tp1,tp2,next_day,end)
   except Exception as ex:skip["unavailable_future_mark_data"]+=1;print("EXIT_REJECT",s,day,str(ex)[:100],flush=True);continue
   if not completed:skip["cannot_exit"]+=1;continue
   notional=equity/3*leverage
   # 20bps of notional roundtrip includes fees and slippage; funding remains unavailable.
   pnl=notional*(gross-COST_BPS/10000)
   before=equity;equity+=pnl
   if equity<=0:raise RuntimeError("Portfolio insolvent under research model")
   highwater=max(highwater,equity);maxdd=min(maxdd,equity/highwater-1)
   busy_until=exits[-1]["ts"]+300000
   row={"signal_day":str(day),"symbol":s,"ranking":p["rank_within_fixed_universe"],"pattern":p["pattern"],
        "entry_time":dt.datetime.fromtimestamp(tr["ts"]/1000,dt.timezone.utc).isoformat(),
        "entry_price":tr["entry"],"stop_mark":tr["stop"],"tp1":tp1,"tp2":tp2,
        "average_rr":round((r1+r2)/2,3),"leverage":round(leverage,3),
        "notional":round(notional,2),"portfolio_before":round(before,4),
        "pnl_portfolio":round(pnl,6),"portfolio_after":round(equity,4),
        "exit_events":exits}
   trades.append(row)
 return {"end_nav":round(equity/cap,5),"return_pct":round((equity/cap-1)*100,3),
         "closed_trade_max_dd_pct":round(100*maxdd,3),
         "completed_trades":len(trades),"win_rate_pct":round(100*sum(x["pnl_portfolio"]>0 for x in trades)/len(trades),2) if trades else None,
         "reason_counts":dict(skip),"trades":trades,"warning":"Closed-trade DD understates intraday DD; no funding or liquidation model"}
def main():
 daily=daily_load()
 periods=[("research_2025",dt.date(2025,1,1),dt.date(2025,12,31)),
          ("holdout_2026",dt.date(2026,1,1),END)]
 report={"version":"v0.1-fixed-universe-altcoins","status":"RESEARCH_BIASED_FIXED_UNIVERSE",
         "source":"Binance official spot monthly 1d, USD-M perpetual 5m kline and markPriceKlines archives",
         "universe":list(ALT),"ranking_definition":"Yesterday-to-today UTC daily close return top ten of fixed altcoin pool, not full exchange rolling 24h leaderboard",
         "biases":["Survivorship bias: fixed tokens chosen today, not historically complete delisted universe",
                   "Selection bias: top 10 among these 16 coins, not true Binance historical top 10",
                   "Unverified original author's discretionary pattern approximations",
                   "Historical funding rates not applied; no liquidation or stop order fill simulation",
                   "Closed-trade max drawdown ignores intratrade mark-to-market drawdown",
                   "If futures mark-price archives unavailable, trades are skipped, not fabricated"],
         "cost_bps_roundtrip_notional":COST_BPS,"periods":{}}
 for name,start,end in periods:
  n,cnt,candidates,coin_counts=candidate_scan(daily,start,end)
  result=run_period(daily,candidates,start,end)
  report["periods"][name]={"days":n,"stage_counts":dict(cnt),"daily_candidates":len(candidates),
                           "candidate_counts":dict(coin_counts),"result":result}
  print("ALT_PERIOD",name,"days",n,"stages",dict(cnt),"candidates",len(candidates),
        "trades",result["completed_trades"],"return",result["return_pct"],flush=True)
 (ROOT/"altcoin_historical_v1.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
 with (ROOT/"altcoin_historical_v1_trades.csv").open("w",newline="",encoding="utf8") as f:
  cols=["period","signal_day","symbol","ranking","pattern","entry_time","entry_price","stop_mark","tp1","tp2","average_rr","leverage","notional","pnl_portfolio","portfolio_after"]
  wr=csv.DictWriter(f,fieldnames=cols);wr.writeheader()
  for name,p in report["periods"].items():
   for x in p["result"]["trades"]:wr.writerow({k:(name if k=="period" else x.get(k)) for k in cols})
 md=["# Bit浪浪山寨币历史回测 v0.1：固定币池探索性版本","",
     "**这是真实币种历史数据的山寨币回测，不是BTC回测；但不是完整历史全市场策略复现。**",
     "不包含历史下架币，不是真实全市场24小时榜单；结果可能存在明显幸存者偏差。","",
     "## 研究范围",
     f"区间：{START} 至 {END}，预热始于 {WARMUP}；{len(ALT)}种山寨币（预先固定），每日从其中按UTC日涨幅选10种。",
     "执行：前一完整日K形成信号→次日永续合约5m拐点确认→下一根5m开盘成交；mark触发止损；两档历史阻力止盈。",
     f"止损缓冲0.75%；平均R≥3；合约资金为净资产1/3，山寨杠杆≤5；往返成本{COST_BPS}bp（按名义本金）；资金费率尚未计入。",
     "","## 按时间划分结果",
     "| 区间 | 日终检查（币次） | 日线符合全部条件 | 完成交易 | 总收益 | 已平仓权益最大回撤 | 胜率 |",
     "|---|---:|---:|---:|---:|---:|---:|"]
 for name,p in report["periods"].items():
  x=p["result"];c=p["stage_counts"]
  md.append(f"| {name} | {c.get('ranked',0)} | {c.get('daily_all',0)} | {x['completed_trades']} | {x['return_pct']:+.3f}% | {x['closed_trade_max_dd_pct']:.3f}% | {x['win_rate_pct'] if x['win_rate_pct'] is not None else '—'} |")
  md.append(f"\n{name} 否决统计：{x['reason_counts']}。")
 md+=["","## 限制与下一步（必须完成）"]
 md += ["- "+x for x in report["biases"]]
 md += ["- 需增加全交易所历史符号索引（含下架币）、逐小时24h榜单重建、资金费率和逐日盯市NAV，再进行walk-forward与参数冻结。"]
 (ROOT/"altcoin_historical_v1.md").write_text("\n".join(md)+"\n",encoding="utf8")
 print("ALTCOIN_BACKTEST_RESEARCH_COMPLETED",flush=True)
if __name__=="__main__":main()
