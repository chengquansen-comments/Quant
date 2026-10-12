#!/usr/bin/env python3
"""Point-in-time historical altcoin leaderboard and three *separate* leader gates.

The universe comes from ALL historical Binance archive symbol prefixes,
including delisted markets. The daily 24h return is measured at 00:00 UTC
using the last two COMPLETE UTC daily candle closes, never future bars.
This is NOT a reconstruction of an intraday exchange ticker leaderboard.
No fixed current-day coin set, no substituted gainers if top-ten lack history.
"""
from __future__ import annotations
import collections
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime as dt
import hashlib
import io
import json
import math
import os
import pathlib
import statistics as stats
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import csv
import zipfile

ROOT=pathlib.Path(__file__).parent
CACHE=ROOT/".cache_pit"
S3="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DATA="https://data.binance.vision"
PREFIX="data/spot/monthly/klines/"
START=dt.date.fromisoformat(os.environ.get("PIT_START","2025-10-01"))
END=dt.date.fromisoformat(os.environ.get("PIT_END","2025-10-07"))
# 92 closed daily candles precede the beginning of October 2025.
HISTORY_MONTHS=4
MIN_DAILY_HISTORY=90
MAX_WORKERS=int(os.environ.get("PIT_WORKERS","24"))
RESEARCH_BOX_MAX_WIDTH=.35
RESEARCH_OVERHEAD_CLEARANCE=.08
RESEARCH_FIRST_WAVE_VOLUME=1.20
RESEARCH_LOOKBACK_DAYS=60
BASE=START.replace(day=1)
for _ in range(HISTORY_MONTHS):
 BASE=(BASE-dt.timedelta(days=1)).replace(day=1)
MONTH_END=END.replace(day=1)
LONG_RANGE=os.environ.get("PIT_LONG_RANGE","0")=="1"
MAX_SPAN_DAYS=1500 if LONG_RANGE else 63
if START>END or (END-START).days>=MAX_SPAN_DAYS:raise ValueError(f"PIT window exceeds bounded {MAX_SPAN_DAYS}-day range")
if START.year!=END.year and not LONG_RANGE:raise ValueError("Cross-year coverage requires explicit PIT_LONG_RANGE=1")
if END>dt.date(2026,9,30):raise ValueError("Research window must end by last fully archived Sept 2026 month")
if MAX_WORKERS<1 or MAX_WORKERS>40:raise ValueError("PIT_WORKERS out of bounds")

def get(url,retries=3):
 err=None
 for attempt in range(retries):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/xml,text/csv,application/zip"}),timeout=30) as response:
    return response.read()
  except urllib.error.HTTPError as e:
   if e.code in (404,403):raise
   err=e
  except (urllib.error.URLError,TimeoutError,OSError) as e:err=e
  time.sleep(min(2**attempt,4))
 raise RuntimeError(f"REQUEST_FAILED {url}: {err}")

def list_pages(prefix,delimiter="/"):
 token=None
 seen=set()
 while True:
  query={"list-type":"2","max-keys":"1000","prefix":prefix,"delimiter":delimiter}
  if token:query["continuation-token"]=token
  raw=get(S3+"?"+urllib.parse.urlencode(query))
  root=ET.fromstring(raw)
  if not root.tag.endswith("ListBucketResult"):raise RuntimeError("S3 listing malformed")
  yield root
  truncated=root.findtext("{*}IsTruncated")=="true"
  if not truncated:break
  next_token=root.findtext("{*}NextContinuationToken")
  if not next_token or next_token in seen:raise RuntimeError("S3 listing missing/duplicate continuation token")
  seen.add(next_token);token=next_token

def historical_symbols():
 out=set()
 for page in list_pages(PREFIX):
  for pre in page.findall("{*}CommonPrefixes/{*}Prefix"):
   if pre.text and pre.text.startswith(PREFIX):
    s=pre.text[len(PREFIX):].strip("/")
    if s.endswith("USDT") and s not in ("BTCUSDT","ETHUSDT") and s.isalnum():
     out.add(s)
 if len(out)<300:raise RuntimeError(f"FAIL_CLOSED: suspiciously small full historic symbol inventory {len(out)}")
 return sorted(out)

def expected_months():
 y,m=BASE.year,BASE.month
 while (y,m)<=(MONTH_END.year,MONTH_END.month):
  yield (y,m)
  y,m=(y+1,1) if m==12 else (y,m+1)

def monthly_inventory(symbol):
 """Check actual archive keys for ALL warmup years; delisted pairs remain discoverable."""
 allowed=set(expected_months())
 known={}
 for year in sorted({y for y,m in allowed}):
  prefix=f"{PREFIX}{symbol}/1d/{symbol}-1d-{year}-"
  for page in list_pages(prefix,delimiter=""):
   for e in page.findall("{*}Contents/{*}Key"):
    key=e.text
    if not key or not key.endswith(".zip"):continue
    leaf=key.split("/")[-1]
    try:
     yy,mm=map(int,leaf.removesuffix(".zip").split("-")[-2:])
    except (ValueError,IndexError):continue
    if (yy,mm) in allowed:known[(yy,mm)]=key
 return symbol,known

def parse_archive(raw,symbol,ym):
 try:
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   csvname=next(n for n in z.namelist() if n.endswith(".csv"))
   rows=list(csv.reader(io.TextIOWrapper(z.open(csvname),encoding="utf-8-sig")))
 except (zipfile.BadZipFile,StopIteration,UnicodeError) as e:raise RuntimeError(f"CORRUPT_ARCHIVE {symbol} {ym}") from e
 out=[]
 for row in rows:
  if len(row)<6:continue
  try:
   ts=int(row[0])
   if ts>10**14:ts//=1000
   o,h,l,c,v=map(float,row[1:6])
  except (ValueError,IndexError):continue # header, if any
  if not (ts%86400000==0 and all(math.isfinite(x) for x in (o,h,l,c,v)) and 0<l<=min(o,c)<=max(o,c)<=h and v>=0):
   raise RuntimeError(f"INVALID_DAILY_BAR {symbol} {ym} {ts}")
  out.append({"t":ts,"o":o,"h":h,"l":l,"c":c,"v":v})
 if not out:raise RuntimeError(f"EMPTY_ARCHIVE {symbol} {ym}")
 # Binance archive 2026-02 AXSUSDT contains one byte-identical duplicate
 # 1d bar on 2026-02-10. Discard ONLY identical copies; conflicting duplicates fail.
 # Genuine missing days remain missing, never forward-filled.
 clean=[]
 for bar in out:
  if clean and bar["t"]==clean[-1]["t"]:
   if bar!=clean[-1]:raise RuntimeError(f"CONFLICTING_DUPLICATE_DAILY_BAR {symbol} {ym} {bar['t']}")
   print("EXACT_DUPLICATE_DAILY_CANDLE_DISCARDED",symbol,ym,bar["t"],flush=True)
   continue
  if clean and (bar["t"]<clean[-1]["t"] or
                (bar["t"]-clean[-1]["t"])%86400000!=0):
   raise RuntimeError(f"INVALID_MONTHLY_TIMESTAMP_ORDER {symbol} {ym}")
  clean.append(bar)
 return clean

def month_data(item):
 sym,ym,key=item
 filename=key.split("/")[-1]
 cache=CACHE/sym/filename
 if cache.is_file():raw=cache.read_bytes()
 else:
  raw=get(DATA+"/"+urllib.parse.quote(key,safe="/"))
  cache.parent.mkdir(parents=True,exist_ok=True)
  cache.write_bytes(raw)
 bars=parse_archive(raw,sym,ym)
 return sym,ym,{"sha256":hashlib.sha256(raw).hexdigest(),"bars":len(bars),"internal_gap_days":sum((bars[i]["t"]-bars[i-1]["t"])//86400000-1 for i in range(1,len(bars))),"archive_key":key},bars

def dayts(d):return int(dt.datetime.combine(d,dt.time(),dt.timezone.utc).timestamp()*1000)
def ret(a,b):return a/b-1 if b else 0
def index_days(rows):
 return {x["t"]:x for x in rows}
def last_k(seq,d,k):
 end=dayts(d)
 part=[]
 for shift in range(k-1,-1,-1):
  x=seq.get(end-shift*86400000)
  if x is None:return None
  part.append(x)
 return part

def relative_resistance(a):
 """Nearest CONFIRMED 2+2 day swing high above last price; bounded history."""
 cur=a[-1]["c"];highs=[]
 for i in range(2,len(a)-2):
  x=a[i]["h"]
  if x>max(a[i-1]["h"],a[i-2]["h"]) and x>=max(a[i+1]["h"],a[i+2]["h"]) and x>cur:
   highs.append(x)
 closest=min(highs,default=None)
 space=ret(closest,cur) if closest is not None else None
 # Higher than all observed highs is a qualitative open-sky situation
 # but 90d window CANNOT substantiate all-time price discovery.
 pass_= closest is None or space>=RESEARCH_OVERHEAD_CLEARANCE
 return {"passed_research_proxy":pass_,"nearest_90d_confirmed_high":closest,
         "upside_distance_pct":round(space*100,2) if space is not None else None,
         "no_overhead_within_90d":closest is None}

def box_source(a):
 """Require prior 14d box followed by a breakout within last 60d."""
 n=len(a)
 for i in range(n-2,max(14,n-RESEARCH_LOOKBACK_DAYS)-1,-1):
  b=a[i-14:i];lo=min(x["l"] for x in b);hi=max(x["h"] for x in b)
  if lo<=0 or hi/lo-1>RESEARCH_BOX_MAX_WIDTH:continue
  if a[i]["c"]>hi and a[i]["v"]>stats.mean(x["v"] for x in a[i-7:i])*1.2:
   return {"breakout_day_utc":dt.datetime.fromtimestamp(a[i]["t"]/1000,dt.timezone.utc).date().isoformat(),
           "box_low":lo,"box_high":hi,"box_days":14,"box_width_pct":round((hi/lo-1)*100,3)}
 return None

def btc_wave(b):
 """Only evaluate last 30 closed days for 14d BTC breakout."""
 wave=None
 for i in range(max(14,len(b)-30),len(b)):
  if b[i]["c"]>max(x["h"] for x in b[i-14:i]) and b[i]["c"]>b[i-7]["c"]:
   wave=i
 active=wave is not None and b[-1]["c"]>stats.mean(x["c"] for x in b[-20:]) and b[-1]["c"]>b[-8]["c"]
 return active,wave

def hard_gates(a,b):
 """All observations aligned with SAME historical daily timestamps; none from future."""
 if len(a)!=len(b) or any(x["t"]!=y["t"] for x,y in zip(a,b)):
  raise ValueError("misaligned full history")
 bx=box_source(a)
 pressure=relative_resistance(a)
 gate1=bx is not None and pressure["passed_research_proxy"]
 market,w=btc_wave(b)
 # Original second gate: alt rises with volume in BTC's INITIAL wave.
 first=False
 if market and w is not None:
  for k in range(max(7,w-3),min(len(a)-1,w+4)+1):
   meanv=stats.mean(x["v"] for x in a[k-7:k])
   if a[k]["c"]>a[k-1]["c"] and meanv>0 and a[k]["v"]>=RESEARCH_FIRST_WAVE_VOLUME*meanv:
    first=True;break
 # Original third gate: relative strength when BTC declines.
 diffs=[]
 for i in range(len(b)-14,len(b)):
  if b[i]["c"]<b[i-1]["c"]:
   diffs.append(ret(a[i]["c"],a[i-1]["c"])-ret(b[i]["c"],b[i-1]["c"]))
 strength=len(diffs)>=3 and stats.median(diffs)>=0
 return {"market_spring_summer_proxy":market,
         "hard1_good_daily_structure":gate1,
         "hard1_box_evidence":bx,"hard1_overhead_evidence":pressure,
         "hard2_first_wave_volume":first,
         "hard3_relative_strength":strength,"hard3_btc_down_days":len(diffs),
         "hard3_median_relative_pct":round(stats.median(diffs)*100,3) if diffs else None,
         "qualified_research_proxy":bool(market and gate1 and first and strength)}

def reconstruct(data,day):
 """Rank ALL same-day historically observed USDT symbols; never backfill the original top-ten."""
 stamp=dayts(day)
 raw=[]
 for s,rows in data.items():
  if s in ("BTCUSDT","ETHUSDT"):continue
  a=rows.get(stamp);b=rows.get(stamp-86400000)
  if a and b and a["c"]>0 and b["c"]>0:
   raw.append({"symbol":s,"pct_utc_24h_close_to_close":round(100*ret(a["c"],b["c"]),6),
               "close":a["c"],"volume_base":a["v"]})
 raw.sort(key=lambda x:(-x["pct_utc_24h_close_to_close"],x["symbol"]))
 original=raw[:10]
 out=[]
 for rank,r in enumerate(original,1):
  sym=r["symbol"]
  az=last_k(data[sym],day,MIN_DAILY_HISTORY)
  bz=last_k(data["BTCUSDT"],day,MIN_DAILY_HISTORY)
  if az is None or bz is None:
   check={"qualified_research_proxy":False,"reason":"original_top10_has_less_than_90_complete_daily_bars_no_replacement"}
  else:
   check=hard_gates(az,bz)
   if not check["qualified_research_proxy"]:
    check["reason"]="did_not_pass_all_3_original_leader_gate_proxies_or_market_temperature"
  out.append({"rank":rank,**r,"leader_gate":check})
 return {"as_of_utc":(dt.datetime.combine(day+dt.timedelta(days=1),dt.time(),dt.timezone.utc)).isoformat(),
         "ranking_time":"UTC 00:00 after fully closed daily candle","universe_observed_24h":len(raw),
         "original_market_top10":out,"qualified_symbols":[x["symbol"] for x in out if x["leader_gate"]["qualified_research_proxy"]]}

WATCHLIST_MAX=8
WATCHLIST_TTL_DAYS=30 # Research-only TTL, not a number from original MD.

def evolve_watchlist(data, snapshot, day, pool):
 """Original method: leaderboard -> qualified 4-8 coin watchlist -> LATER retest entry.

 Chronological admission. No current-day top10 requirement after prior qualification.
 Every admission must cite a historically known original top-ten qualifying event.
 """
 drops=[]
 for sym,item in list(pool.items()):
  age=(day-dt.date.fromisoformat(item["admission_day"])).days
  bars=data.get(sym,{})
  last=bars.get(dayts(day))
  low=item["admission_box_low"]
  if age>WATCHLIST_TTL_DAYS:
   drops.append({"symbol":sym,"reason":"watchlist_ttl_30d_research_proxy"});pool.pop(sym)
  elif last is None or last["c"]<low*.97:
   drops.append({"symbol":sym,"reason":"no_spot_daily_trading_or_lost_original_box_floor"});pool.pop(sym)
 for raw in snapshot["original_market_top10"]:
  if not raw["leader_gate"]["qualified_research_proxy"]:continue
  sym=raw["symbol"]
  if sym in pool:
   pool[sym]["last_qualified_top10_day"]=str(day)
   continue
  bx=raw["leader_gate"]["hard1_box_evidence"]
  if bx is None:raise RuntimeError("qualified symbol lacks observed historical box")
  pool[sym]={"symbol":sym,"admission_day":str(day),
             "admission_as_of_utc":snapshot["as_of_utc"],
             "rank_at_admission":raw["rank"],"admission_box_low":bx["box_low"],
             "admission_box_high":bx["box_high"],
             "last_qualified_top10_day":str(day)}
 # High-priority leaderboard leaders first; on rank tie prefer recent admission.
 chosen=sorted(pool.values(),key=lambda x:(x["rank_at_admission"],-dt.date.fromisoformat(x["admission_day"]).toordinal(),x["symbol"]))
 if len(chosen)>WATCHLIST_MAX:
  for row in chosen[WATCHLIST_MAX:]:
   pool.pop(row["symbol"],None)
   drops.append({"symbol":row["symbol"],"reason":"watchlist_max8_priority"})
 btc=last_k(data["BTCUSDT"],day,90)
 market=bool(btc and btc_wave(btc)[0])
 snapshot["watchlist"]=[dict(x,market_temperature_pass_on_day=market) for x in chosen[:WATCHLIST_MAX]]
 snapshot["watchlist_removals"]=drops
 snapshot["watchlist_policy"]={"limit":WATCHLIST_MAX,"ttl_days_research_proxy":WATCHLIST_TTL_DAYS,
                               "original_top10_needed_for_admission_only":True,
                               "future_buypoints_can_trigger_off_leaderboard":True}
 return pool

def gather():
 historical=historical_symbols()
 symbols=["BTCUSDT","ETHUSDT"]+historical
 print("HISTORIC_SPOT_USDT_SYMBOL_PREFIXES",len(historical),"incl possible delistings",flush=True)
 months_set=set(expected_months())
 listings={}
 failures=[]
 with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
  futs={pool.submit(monthly_inventory,s):s for s in symbols}
  for f in as_completed(futs):
   s=futs[f]
   try: _,found=f.result();listings[s]=found
   except Exception as e:failures.append((s,str(e)))
 if failures:raise RuntimeError(f"FAIL_CLOSED symbol archive inventory incomplete: {failures[:8]}; {len(failures)} errors")
 tasks=[(s,ym,key) for s,li in listings.items() for ym,key in li.items()]
 print("ARCHIVE_MONTH_FILES",len(tasks),"symbols_having_period_data",sum(bool(x) for x in listings.values()),flush=True)
 if len(tasks)<500:raise RuntimeError(f"FAIL_CLOSED far too few full market archive files ({len(tasks)})")
 result=collections.defaultdict(list);manifest=[];errors=[]
 with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
  futures={pool.submit(month_data,item):item for item in tasks}
  for f in as_completed(futures):
   try:
    s,ym,m,bar=f.result()
    result[s].extend(bar);manifest.append({"symbol":s,**m})
   except Exception as e:errors.append((futures[f],str(e)))
 if errors:raise RuntimeError(f"FAIL_CLOSED archive coverage incomplete, {len(errors)} download failures: {errors[:6]}")
 bysym={}
 for s,rows in result.items():
  if len(set(x["t"] for x in rows))!=len(rows):raise RuntimeError(f"DUPLICATED_HISTORY {s}")
  bysym[s]=index_days(rows)
 if "BTCUSDT" not in bysym:raise RuntimeError("BTC control missing")
 return historical,sorted(manifest,key=lambda x:(x["symbol"],x["archive_key"])),bysym

def main():
 old={"status":"INVALID_FOR_STRATEGY_ASSESSMENT",
      "reason":"Legacy 53 trades came from a 16-coin ex-post fixed universe, not contemporaneous market top-10"}
 symbols,manifest,data=gather()
 snapshots=[]
 warmup_snapshots=[]
 pool={}
 warmup_day=START-dt.timedelta(days=WATCHLIST_TTL_DAYS)
 while warmup_day<START:
  warmup=reconstruct(data,warmup_day)
  if warmup["universe_observed_24h"]<200:raise RuntimeError(f"FAIL_CLOSED warmup historical universe insufficient: {warmup_day}")
  pool=evolve_watchlist(data,warmup,warmup_day,pool)
  warmup_snapshots.append(warmup)
  warmup_day+=dt.timedelta(days=1)
 print("PIT_PRESTART_WATCHLIST_WARMUP",len(warmup_snapshots),"remaining",list(pool),flush=True)
 day=START
 while day<=END:
  r=reconstruct(data,day)
  if r["universe_observed_24h"]<200:
   raise RuntimeError(f"FAIL_CLOSED insufficient historically observed spot pairs on {day}: {r['universe_observed_24h']}")
  pool=evolve_watchlist(data,r,day,pool)
  snapshots.append(r)
  print("PIT_RANK",day,"universe",r["universe_observed_24h"],"top10",
        ",".join(x["symbol"] for x in r["original_market_top10"]),
        "qualified",r["qualified_symbols"],flush=True)
  day+=dt.timedelta(days=1)
 output={"version":"point-in-time-universe-v1","status":"HISTORICAL_UNIVERSE_RECONSTRUCTED",
         "study_dates":[str(START),str(END)],"timezone":"UTC",
         "continuous_day_count":(END-START).days+1,"cross_year":START.year!=END.year,
         "market":"Binance SPOT USDT historical archive; original daily top10 never substituted",
         "universe_method":"Enumerate complete exchange historical monthly archive symbol prefix index, including older/delisted pairs; require actual 1d OHLCV present at as-of timestamp.",
         "rank_method":"Past 24h exactly at UTC midnight via prior two closed 1d candles, not intraday 24h ticker snapshot",
         "observed_historical_symbols_inventory_count":len(symbols),
         "archives_loaded":len(manifest),"archive_manifest":manifest,
         "snapshots":snapshots,
         "warmup_snapshots":warmup_snapshots,
         "watchlist_mode":"PIT original top10 admission, retain up to 8 for later pullback (research TTL 30d)",
         "previous_backtest_assessment":old,
         "limitations":["Historical trading/halt status not directly reconstructed from exchangeInfo point-in-time; observed OHLCV proves traded but not exact status at instant",
                        "Exact 24-hour Binance ticker last-price vs prior-price is approximated by UTC close-to-close, not intra-day rolling ranking",
                        "Missing <2 completed daily bars cannot be ranked; newly listed assets may require first-trade data",
                        "Sparse historical trading or suspensions are preserved as missing calendar days, never forward-filled",
                        "Three original discretionary leader criteria approximated by declared research thresholds; not guaranteed exact trader interpretation",
                        "Watchlist expiry 30 days, max8, box invalidation 3% are research proxies not specified numeric thresholds in original MD",
                        "Ranking discovery includes delisted symbol prefixes but cannot certify archive completeness beyond public S3 listing",
                        "Not a profit backtest yet: execution and trade cost simulation must follow historical top10 and all three gates"]}
 (ROOT/"historical_pit_universe_v1.json").write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf8")
 lines=["# Bit浪浪历史当时选币恢复｜v1","",
        "**原固定16币回测53笔交易作废作为正式策略证据。**",
        f"历史存档中枚举出 {len(symbols)} 个USDT交易对名称（包括可能已下架交易对），成功载入 {len(manifest)} 份官方月K线文件。",
        f"观察池入选至少向前预热 {len(warmup_snapshots)} 个完整日榜单，防止窗口起点无法识别上个月已入选龙头。",
        "",
        "榜单为UTC每日00:00截点上一根完整日K相对前日收盘涨幅；并非精确盘中24小时ticker历史档案。",
        "第一层还原原始涨幅前十（不因不足90根K线而替补），第二层独立检查日线盘整/压力、BTC首波同步、回调抗跌三项门槛。",
        "",
        "| UTC截点 | 当时可排名交易对 | 原始涨幅前十 | 当日新增合格龙头 | 历史龙头观察池 |",
        "|---|---:|---|---|---|"]
 for s in snapshots:
  lines.append(f"| {s['as_of_utc'][:10]} | {s['universe_observed_24h']} | "+", ".join(f"{x['symbol']}({x['pct_utc_24h_close_to_close']:+.1f}%)" for x in s["original_market_top10"])+f" | {', '.join(s['qualified_symbols']) or '无'} | {', '.join(x['symbol'] for x in s['watchlist']) or '无'} |")
 lines+=["","## 重要范围与诚实性说明",*["- "+e for e in output["limitations"]],"",
         "此阶段首先排除旧版固定币池选错币的问题；三门槛代理通过不等于已验证全部人工判断。"]
 (ROOT/"historical_pit_universe_v1.md").write_text("\n".join(lines)+"\n",encoding="utf8")
 print("PIT_UNIVERSE_COMPLETED",len(symbols),len(manifest),len(snapshots),flush=True)
if __name__=="__main__":main()
