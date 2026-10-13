#!/usr/bin/env python3
"""Binance-only PUBLIC market adapter for Bit浪浪 C paper trading.

Public spot and USDⓈ-M REST only. NO API key, signing, orders or account API.
No cross-exchange fallback: Binance spot and Binance futures/mark must agree.
Inputs use exclusively fully CLOSED daily/5m candles, except CURRENT new
5m OPEN for a conditional paper entry, which never uses future candle high/low.

Daily ranking exactly reproduces frozen PIT P2 UTC close-to-close across
ALL currently TRADING spot USDT symbols (not current 24h rolling ticker).
At midnight this costs hundreds of public spot daily endpoints ONCE daily;
all missing active-symbol API requests fail closed rather than mis-rank.
"""
from __future__ import annotations
import concurrent.futures,datetime as dt,json,math,time,urllib.error,urllib.parse,urllib.request
import paper_shared as shared

SPOT_BASE="https://data-api.binance.vision"
FUTURES_BASE="https://fapi.binance.com"
MAX_SPOT_WORKERS=12
MAX_5M_REPLAY=1440
USER_AGENT={"User-Agent":"Bitlanglang-paper-C-public-research/1.0"}

class MarketError(RuntimeError):pass

def _http_json(url,retries=3):
 last=None
 for i in range(retries):
  try:
   req=urllib.request.Request(url,headers=USER_AGENT)
   with urllib.request.urlopen(req,timeout=26) as r:
    status=r.status
    if status!=200:raise MarketError(f"HTTP_{status}")
    raw=r.read()
   decoded=json.loads(raw)
   if isinstance(decoded,dict) and "code" in decoded and "msg" in decoded:
    raise MarketError(f"BINANCE_API_CODE_{decoded['code']}: {str(decoded['msg'])[:180]}")
   return decoded
  except (urllib.error.URLError,TimeoutError,OSError,json.JSONDecodeError,MarketError) as e:
   last=e
   if isinstance(e,urllib.error.HTTPError) and e.code in (401,403,451):break
   if i<retries-1:time.sleep(i+1)
 raise MarketError(f"BINANCE_PUBLIC_DATA_UNAVAILABLE {url.split('?')[0]} {type(last).__name__}: {last}")

class BinancePublic:
 def __init__(self,spot_base=SPOT_BASE,futures_base=FUTURES_BASE,request=_http_json):
  self.spot_base=spot_base
  self.futures_base=futures_base
  self.request=request
 def _get(self,market,path,**params):
  root=self.spot_base if market=="spot" else self.futures_base
  url=root+path
  if params:url+="?"+urllib.parse.urlencode(params)
  return self.request(url)
 def server_ms(self):
  sp=self._get("spot","/api/v3/time")
  fu=self._get("futures","/fapi/v1/time")
  if not isinstance(sp.get("serverTime"),int) or not isinstance(fu.get("serverTime"),int):
   raise MarketError("INVALID_BINANCE_CLOCK")
  if abs(sp["serverTime"]-fu["serverTime"])>120000:
   raise MarketError("SPOT_FUTURES_CLOCK_DIVERGENCE")
  return fu["serverTime"]
 def active_spot_symbols(self):
  rows=self._get("spot","/api/v3/exchangeInfo")["symbols"]
  symbols=sorted({x["symbol"] for x in rows if x.get("quoteAsset")=="USDT"
                  and x.get("status")=="TRADING" and x.get("isSpotTradingAllowed",True)
                  and x["symbol"].endswith("USDT")})
  if len(symbols)<80 or "BTCUSDT" not in symbols:
   raise MarketError(f"SPOT_UNIVERSE_SUSPICIOUSLY_SMALL {len(symbols)}")
  return symbols
 def active_usdm_symbols(self):
  items=self._get("futures","/fapi/v1/exchangeInfo")["symbols"]
  return {x["symbol"] for x in items if x.get("quoteAsset")=="USDT"
          and x.get("contractType")=="PERPETUAL" and x.get("status")=="TRADING"}
 def _ohlc(self,market,symbol,interval,start_ms=None,end_ms=None,limit=100):
  params={"symbol":symbol,"interval":interval,"limit":limit}
  if start_ms is not None:params["startTime"]=start_ms
  if end_ms is not None:params["endTime"]=end_ms
  prefix="/api/v3/klines" if market=="spot" else "/fapi/v1/klines"
  rows=self._get(market,prefix,**params)
  if not isinstance(rows,list):raise MarketError("NON_LIST_KLINES")
  d={}
  for x in rows:
   ts=int(x[0])
   if start_ms is not None and ts<start_ms:continue
   if end_ms is not None and ts>end_ms:continue
   if ts in d:raise MarketError("DUPLICATE_BINANCE_KLINE")
   d[ts]=shared.to_candle(x,ts)
  return d
 def _mark(self,sym,start,end,limit):
  rows=self._get("futures","/fapi/v1/markPriceKlines",
                 symbol=sym,interval="5m",startTime=start,endTime=end,limit=limit)
  if not isinstance(rows,list):raise MarketError("NON_LIST_MARK_KLINES")
  d={}
  for x in rows:
   ts=int(x[0])
   if ts<start or ts>end:continue
   if ts in d:raise MarketError("DUPLICATE_MARK_BAR")
   d[ts]=shared.to_candle(x,ts)
  return d
 def _spot_daily(self,sym,day,limit=2):
  end=shared.pit.dayts(day)+shared.DAY_MS-1
  result=self._ohlc("spot",sym,"1d",end_ms=end,limit=limit)
  # All fetched candles must be on their natural UTC midnight boundary.
  if any(t%shared.DAY_MS for t in result):raise MarketError("INVALID_DAILY_UTC_ALIGNMENT")
  return result
 def ranked_daily_snapshot(self,day,existing_watchlist):
  """One expensive ALL-ACTIVE-PARITY snapshot per closed UTC day.

  A new spot symbol with 0-1 fully closed daily bars is included in the
  completeness count but cannot rank (same as frozen PIT methodology).
  Any HTTP error or missing oldest/latest required candle aborts; never
  substitute yesterday's rank or current rolling 24hr ticker.
  """
  symbols=self.active_spot_symbols()
  data={}
  failures=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_SPOT_WORKERS) as pool:
   jobs={pool.submit(self._spot_daily,sym,day,2):sym for sym in symbols}
   for fut in concurrent.futures.as_completed(jobs):
    sym=jobs[fut]
    try:data[sym]=fut.result()
    except Exception as exc:failures.append(f"{sym}: {type(exc).__name__}: {str(exc)[:110]}")
  if failures:raise MarketError(f"INCOMPLETE_ALL_SPOT_RANKING {len(failures)} failures={failures[:8]}")
  last=shared.pit.dayts(day)
  # A symbol listed today may lack old history. But each symbol with any
  # data must not silently replace missing most recent candle.
  stale=[sym for sym,d in data.items() if d and last not in d]
  if stale:raise MarketError(f"STALE_ACTIVE_SPOT_DAILY_SYMBOLS {len(stale)} {stale[:10]}")
  # Previously approved 30d leaders can be delisted. They must be
  # removed by the frozen P2 watchlist rule, not cause an endless outage or
  # be silently replaced by a different "top ten" member.
  delisted_watchlist=set(existing_watchlist)-set(symbols)
  for symbol in delisted_watchlist:data[symbol]={}
  wanted=(set(existing_watchlist)&set(symbols))|{"BTCUSDT"}
  # Rank top10 on actual two closed daily candles, not on 24h ticker.
  raw=[]
  for sym,bars in data.items():
   if sym in ("BTCUSDT","ETHUSDT"):continue
   today=bars.get(last);yest=bars.get(last-shared.DAY_MS)
   if today and yest and today["c"]>0 and yest["c"]>0:
    raw.append((-(today["c"]/yest["c"]-1),sym))
  raw.sort()
  if len(raw)<10:raise MarketError("NOT_ENOUGH_CURRENT_SPOT_RANKS")
  wanted|={sym for _,sym in raw[:10]}
  for sym in wanted:
   if sym not in data:raise MarketError(f"FORMER_LEADER_SPOT_UNAVAILABLE {sym}")
   full=self._spot_daily(sym,day,100)
   if last not in full:raise MarketError(f"LEADER_DAILY_CURRENT_BAR_ABSENT {sym}")
   # A delisted watchlist symbol should be removed via P2 daily missing bar.
   # Here current TRADING symbol was fetched; no invented close.
   data[sym]=full
  snap,pool=shared.rebuild_leader_day(day,data,existing_watchlist)
  if [x["symbol"] for x in snap["original_market_top10"]]!=[s for _,s in raw[:10]]:
   raise MarketError("P2_RANK_PARITY_FAILED")
  sig=shared.daily_buy_candidates(snap,data)
  btc=shared.pit.last_k(data["BTCUSDT"],day,90)
  if btc is None:raise MarketError("BTC_90D_PROVENANCE_MISSING")
  btc_close=btc[-1]["c"]
  btc_ma20=sum(x["c"] for x in btc[-20:])/20
  btc_return7=100*(btc_close/btc[-8]["c"]-1)
  btc_high90=max(x["h"] for x in btc)
  breadth_values=[]
  for sym,bars in data.items():
   if sym in ("BTCUSDT","ETHUSDT"):continue
   a=bars.get(last);b=bars.get(last-shared.DAY_MS)
   if a is not None and b is not None and b["c"]>0:
    breadth_values.append(a["c"]/b["c"]-1)
  if len(breadth_values)<80:raise MarketError("ALT_BREADTH_INSUFFICIENT")
  breadth=100*sum(x>0 for x in breadth_values)/len(breadth_values)
  wave=shared.pit.btc_wave(btc)[0]
  market_evidence={"btc_close_utc":btc_close,"btc_ma20_utc":round(btc_ma20,8),
    "btc_return_7d_pct":round(btc_return7,4),
    "btc_below_90d_high_pct":round(100*(btc_close/btc_high90-1),4),
    "btc_first_wave_research_proxy":wave,
    "alt_spot_positive_daily_breadth_pct":round(breadth,4),
    "alt_spot_breadth_sample":len(breadth_values),
    "season_not_authorized_by_original_md_thresholds":True}
  return snap,pool,sig,{"market_evidence":market_evidence,
                         "active_symbols_queried":len(symbols),
                         "rankable_two_closed_daily_symbols":len(raw),
                         "leaders_with_90d_history":sum(len(data[x["symbol"]])>=90 for x in snap["original_market_top10"]),
                         "daily_snapshot_boundary":str(day)}
 def _five(self,symbol,start,end):
  if start%shared.FIVE_MS or end%shared.FIVE_MS:raise MarketError("FIVE_MIN_ALIGNMENT")
  if end<start:return [],{}
  expected=(end-start)//shared.FIVE_MS+1
  if expected>MAX_5M_REPLAY:raise MarketError(f"5M_DATA_GAP_EXCEEDS_REPLAY_BOUND {expected}")
  rows=self._ohlc("futures",symbol,"5m",start_ms=start,
                  end_ms=end+shared.FIVE_MS-1,limit=min(expected+2,1500))
  marks=self._mark(symbol,start,end+shared.FIVE_MS-1,min(expected+2,1500))
  five=[]
  for i in range(expected):
   ts=start+i*shared.FIVE_MS
   if ts not in rows or ts not in marks:
    raise MarketError(f"5M_MARK_OR_TRADES_GAP {symbol} {ts}")
   five.append(rows[ts])
  return five,marks
 def candidate_5m_day(self,symbol,server_ms):
  current=server_ms//shared.FIVE_MS*shared.FIVE_MS
  start=current-current%shared.DAY_MS
  return self._five(symbol,start,current)
 def closed_position_bars(self,symbol,after_ms,server_ms):
  last_complete=server_ms//shared.FIVE_MS*shared.FIVE_MS-shared.FIVE_MS
  start=after_ms+shared.FIVE_MS
  if start>last_complete:return [],{}
  return self._five(symbol,start,last_complete)
 def settled_funding(self,symbol,after_ms,server_ms):
  # This PUBLIC endpoint returns actual settled rates; never lastFundingRate
  # (which is a future forecast) or an invented 8h settlement schedule.
  args={"symbol":symbol,"startTime":max(0,after_ms+1),
        "endTime":server_ms,"limit":1000}
  events=self._get("futures","/fapi/v1/fundingRate",**args)
  if not isinstance(events,list):raise MarketError("FUNDING_RESPONSE_NOT_LIST")
  if len(events)>=1000:raise MarketError("FUNDING_HISTORY_PAGINATION_REQUIRED")
  out=[];seen=set()
  for e in events:
   ts=int(e["fundingTime"]);v=float(e["fundingRate"])
   if ts<=after_ms or ts>server_ms or not math.isfinite(v) or abs(v)>.20:
    raise MarketError("INVALID_ACTUAL_FUNDING_SETTLEMENT")
   if ts in seen:raise MarketError("DUPLICATE_ACTUAL_FUNDING_SETTLEMENT")
   seen.add(ts)
   out.append({"t":ts,"rate":v,"symbol":symbol})
  return sorted(out,key=lambda x:x["t"])
