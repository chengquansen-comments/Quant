#!/usr/bin/env python3
"""Read-only exchange OHLCV collector. Never synthesizes missing candles."""
import datetime as dt, json, pathlib, time, urllib.parse, urllib.request
BASES=[("binance","https://data-api.binance.vision"),("okx","https://www.okx.com")]
def req(base,path,**params):
    url=base+path+"?"+urllib.parse.urlencode(params)
    last=None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=20) as r:return json.load(r)
        except Exception as e:
            last=e
            time.sleep(min(2**attempt,4))
    raise last
def run_binance():
    base=BASES[0][1]
    info=req(base,"/api/v3/exchangeInfo")["symbols"]
    allowed={x["symbol"] for x in info if x["quoteAsset"]=="USDT" and x["status"]=="TRADING" and x.get("isSpotTradingAllowed",True)}
    tick=req(base,"/api/v3/ticker/24hr")
    ranked=sorted((x for x in tick if x["symbol"] in allowed and x["symbol"] not in ("BTCUSDT","ETHUSDT")),key=lambda x:float(x["priceChangePercent"]),reverse=True)
    original_top10=[x["symbol"] for x in ranked[:10]]
    def bars(symbol,tf,n):
        rows=req(base,"/api/v3/klines",symbol=symbol,interval=tf,limit=n)
        now=int(time.time()*1000)
        return [{"ts":int(x[0]),"open":x[1],"high":x[2],"low":x[3],"close":x[4],"volume":x[5],"close_ts":int(x[6])} for x in rows if int(x[6])<now]
    # Daily screening FIRST; never fetch BTC/ETH 5m in the daily scanner.
    coins={s:{"1d":bars(s,"1d",100),"5m":[]} for s in ["BTCUSDT","ETHUSDT"]}
    top=[]
    for t in ranked[:80]:
        s=t["symbol"]
        try:
            one=bars(s,"1d",100)
            if len(one)<90:continue
            coins[s]={"1d":one,"5m":[]};top.append(t)
            if len(top)==10:break
        except Exception:continue
    if len(top)!=10:raise ValueError("Less than ten eligible symbols with 90 closed daily candles")
    selection={"original_top10":original_top10,
               "original_top10_details":[{"symbol":x["symbol"],"priceChangePercent":x["priceChangePercent"],"lastPrice":x.get("lastPrice"),"closeTime":x.get("closeTime")} for x in ranked[:10]],
               "eligible_top10":[x["symbol"] for x in top],
               "excluded":[x for x in original_top10 if x not in {t["symbol"] for t in top}]}
    return "binance",top,coins,selection
def run_okx():
    base=BASES[1][1]
    data=req(base,"/api/v5/market/tickers",instType="SPOT")
    if data.get("code")!="0":raise RuntimeError(str(data)[:200])
    ts=[x for x in data["data"] if x["instId"].endswith("-USDT") and x["instId"] not in ("BTC-USDT","ETH-USDT") and float(x.get("open24h") or 0)>0]
    ranked=sorted(ts,key=lambda x:float(x["last"])/float(x["open24h"])-1,reverse=True)
    def bars(symbol,tf,limit):
        # history-candles returns at most 100 rows per request; 100 closed bars suffice for 90 days
        d=req(base,"/api/v5/market/history-candles",instId=symbol,bar=tf,limit=limit)
        if d.get("code")!="0":raise RuntimeError(str(d)[:200])
        return sorted([{"ts":int(x[0]),"open":x[1],"high":x[2],"low":x[3],"close":x[4],"volume":x[5],"close_ts":int(x[0])+ (86400000 if tf=="1Dutc" else 300000)-1} for x in d["data"] if x[8]=="1"],key=lambda x:x["ts"])
    original_top10=[x["instId"] for x in ranked[:10]]
    # Always finish daily-only selection before any possible 5m HTTP request.
    coins={s:{"1d":bars(s,"1Dutc",100),"5m":[]} for s in ["BTC-USDT","ETH-USDT"]}
    top=[]
    for t in ranked[:80]:
        s=t["instId"]
        try:
            one=bars(s,"1Dutc",100)
            if len(one)<90:continue
            coins[s]={"1d":one,"5m":[]};top.append(t)
            if len(top)==10:break
        except Exception:continue
    if len(top)!=10:raise ValueError("Less than ten eligible symbols with 90 closed daily candles")
    selection={"original_top10":original_top10,
               "original_top10_details":[{"symbol":x["instId"],"priceChangePercent":str((float(x["last"])/float(x["open24h"])-1)*100),"lastPrice":x["last"]} for x in ranked[:10]],
               "eligible_top10":[x["instId"] for x in top],
               "excluded":[x for x in original_top10 if x not in {t["instId"] for t in top}]}
    return "okx",top,coins,selection
def verified_marks(symbols):
    """Optional public Binance USDT perpetual mark prices. Fail closed on outage."""
    try:
        base="https://fapi.binance.com"
        info=req(base,"/fapi/v1/exchangeInfo")["symbols"]
        active={x["symbol"] for x in info if x.get("contractType")=="PERPETUAL" and x.get("status")=="TRADING" and x.get("quoteAsset")=="USDT"}
        raw=req(base,"/fapi/v1/premiumIndex")
        now=int(time.time()*1000)
        return {x["symbol"]:{"status":"VERIFIED","exchange":"binance","symbol":x["symbol"],"contract_type":"PERPETUAL","contract_status":"TRADING","mark_price":x["markPrice"],
                           "observed_utc":dt.datetime.fromtimestamp(int(x["time"])/1000,dt.timezone.utc).isoformat()}
                for x in raw if x["symbol"] in active and x["symbol"] in symbols and 0<=now-int(x["time"])<300000 and float(x["markPrice"])>0}
    except Exception as e:
        print("OPTIONAL_FUTURES_MARK_UNAVAILABLE",type(e).__name__,str(e)[:120])
        return {}

def verified_okx_marks(symbols):
    """Official OKX live USDT linear perpetual + native mark, never mixed with Binance."""
    try:
        base="https://www.okx.com"
        instruments=req(base,"/api/v5/public/instruments",instType="SWAP")
        if instruments.get("code")!="0":raise ValueError("OKX instruments not successful")
        active={x["instId"] for x in instruments["data"] if x.get("state")=="live" and x.get("settleCcy")=="USDT" and x.get("ctType")=="linear"}
        marks=req(base,"/api/v5/public/mark-price",instType="SWAP")
        if marks.get("code")!="0":raise ValueError("OKX mark-price not successful")
        now=int(time.time()*1000)
        result={}
        for x in marks["data"]:
            swap=x["instId"]
            spot=swap.removesuffix("-SWAP")
            if swap in active and spot in symbols and 0<=now-int(x["ts"])<300000 and float(x["markPx"])>0:
                result[spot]={"status":"VERIFIED","exchange":"okx","symbol":spot,"contract_type":"PERPETUAL",
                              "contract_status":"TRADING","mark_price":x["markPx"],
                              "observed_utc":dt.datetime.fromtimestamp(int(x["ts"])/1000,dt.timezone.utc).isoformat()}
        return result
    except Exception as e:
        print("OPTIONAL_OKX_MARK_UNAVAILABLE",type(e).__name__,str(e)[:120])
        return {}

def original_raw_top10_daily(source,original_top10,coins):
    """Preserve daily evidence for ALL actual ranks 1-10, even brand-new
    tokens with under 90 complete daily bars. No rank-11 substitution.
    Existing scanner still keeps its original eligible analysis set.
    """
    now=int(time.time()*1000)
    history={}
    errors={}
    for sym in original_top10:
        if sym in coins and coins[sym].get("1d"):
            history[sym]=coins[sym]["1d"]
            continue
        try:
            if source=="binance":
                rows=req(BASES[0][1],"/api/v3/klines",symbol=sym,interval="1d",limit=100)
                out=[{"ts":int(x[0]),"open":x[1],"high":x[2],"low":x[3],
                      "close":x[4],"volume":x[5],"close_ts":int(x[6])}
                     for x in rows if int(x[6])<now]
            elif source=="okx":
                ans=req(BASES[1][1],"/api/v5/market/history-candles",
                        instId=sym,bar="1Dutc",limit=100)
                if ans.get("code")!="0":raise RuntimeError(str(ans)[:120])
                out=[{"ts":int(x[0]),"open":x[1],"high":x[2],"low":x[3],
                      "close":x[4],"volume":x[5],"close_ts":int(x[0])+86400000-1}
                     for x in ans["data"] if x[8]=="1"]
                out.sort(key=lambda x:x["ts"])
            else:
                raise RuntimeError("UNSUPPORTED_EXCHANGE_FOR_ORIGINAL_TEN")
            history[sym]=out
        except Exception as exc:
            history[sym]=[]
            errors[sym]=f"{type(exc).__name__}: {str(exc)[:140]}"
    if set(history)!=set(original_top10):
        raise RuntimeError("RAW_TOP10_DAILY_EVIDENCE_COVERAGE_BROKEN")
    return history,errors

def eligible_daily_for_five(source,coins,selection,original_daily,now_ms):
    """Only spring/summer + ALL 3 daily gates allow a 5m data request.

    Operates on original rank-1..10 daily evidence, NEVER a 11th+ replacement.
    Previous 5m data cannot be used as a prerequisite to this gate.
    """
    import original_md_diagnostics as original
    btc="BTCUSDT" if source=="binance" else "BTC-USDT"
    eth="ETHUSDT" if source=="binance" else "ETH-USDT"
    btc90=original.bars_of(coins[btc]["1d"],now_ms,capacity=90)
    eth90=original.bars_of(coins[eth]["1d"],now_ms,capacity=90)
    season=original.market_season(btc90,eth90)
    examined={}
    for sym in selection["original_top10"]:
        examined[sym]=original.hard_gates_original_ten(
            sym,original_daily.get(sym,[]),btc90,now_ms,season)
    allowed=[sym for sym in selection["original_top10"]
             if sym in coins and season["new_long_permission"] and
             examined[sym].get("three_hard_gates_individually_pass") is True]
    return {"season":season,"qualified_symbols":allowed,
            "eligible_symbol_count":len(allowed),
            "original_top10_three_hard_gates":examined,
            "five_minute_scan_started":bool(allowed),
            "gate":"SEASON_AND_ALL_THREE_CLOSED_DAILY_GATES",
            "status":"GATE_READY" if allowed else "SKIP_5M"}

def fetch_only_qualified_five(source,eligible,coins):
    """No 5m network calls when eligible list empty. No fallback to unqualified."""
    if not eligible:
        return {"symbols_fetched":[],"five_minute_api_requests":0,
                "reason":"NO_ELIGIBLE_ALT_SKIP_5M"}
    base=BASES[0][1] if source=="binance" else BASES[1][1]
    done=[]
    failures={}
    for sym in eligible:
        try:
            if source=="binance":
                rows=req(base,"/api/v3/klines",symbol=sym,interval="5m",limit=500)
                now=int(time.time()*1000)
                five=[{"ts":int(x[0]),"open":x[1],"high":x[2],"low":x[3],
                       "close":x[4],"volume":x[5],"close_ts":int(x[6])}
                      for x in rows if int(x[6])<now]
            elif source=="okx":
                response=req(base,"/api/v5/market/history-candles",
                             instId=sym,bar="5m",limit=100)
                if response.get("code")!="0":raise ValueError("OKX_5M_ERROR")
                five=sorted([{"ts":int(x[0]),"open":x[1],"high":x[2],
                              "low":x[3],"close":x[4],"volume":x[5],
                              "close_ts":int(x[0])+300000-1}
                             for x in response["data"] if x[8]=="1"],
                            key=lambda x:x["ts"])
            else:raise ValueError("UNSUPPORTED_5M_VENUE")
            if len(five)<50:raise ValueError("QUALIFIED_5M_HISTORY_TOO_SHORT")
            coins[sym]["5m"]=five
            done.append(sym)
        except Exception as exc:
            coins[sym]["5m"]=[]
            failures[sym]=type(exc).__name__+": "+str(exc)[:130]
    return {"symbols_fetched":done,
            "five_minute_api_requests":len(eligible),
            "failed_5m_symbols":failures,
            "reason":"QUALIFIED_ONLY"}

def main():
    errors=[]
    for fn in (run_binance,run_okx):
        try:
            source,top,coins,selection=fn()
            if any(len(v["1d"])<90 for v in coins.values()):
                raise ValueError("Insufficient closed daily candle coverage")
            original_daily,original_errors=original_raw_top10_daily(
                source,selection["original_top10"],coins)
            gate=eligible_daily_for_five(
                source,coins,selection,original_daily,int(time.time()*1000))
            fetched=fetch_only_qualified_five(
                source,gate["qualified_symbols"],coins)
            if not gate["qualified_symbols"] and (
                    fetched["five_minute_api_requests"]!=0 or
                    any(x["5m"] for x in coins.values())):
                raise RuntimeError("UNQUALIFIED_FIVE_MINUTE_FETCH_INVARIANT_BROKEN")
            mark_symbols=fetched["symbols_fetched"]
            result={"status":"COLLECTED","source":source,
                    "collected_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
                    "top10":top,"coins":coins,"selection":selection,
                    "original_top10_daily":original_daily,
                    "original_top10_daily_errors":original_errors,
                    "five_minute_preconditions":gate,
                    "five_minute_collection":fetched,
                    "futures_marks":(
                        verified_marks(mark_symbols) if source=="binance" else
                        verified_okx_marks(mark_symbols)) if mark_symbols else {}}
            break
        except Exception as e:errors.append(f"{fn.__name__}: {type(e).__name__}: {e}")
    else:result={"status":"SOURCE_UNAVAILABLE","errors":errors,"collected_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"coins":{}}
    out=pathlib.Path("bitlanglang/evidence.json")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
    print("status",result["status"],"source",result.get("source"),"symbols",len(result["coins"]),
          "eligible_altcoins",result.get("five_minute_preconditions",{}).get("eligible_symbol_count",0),
          "five_minute_api_requests",result.get("five_minute_collection",{}).get("five_minute_api_requests",0))
    if result["status"]!="COLLECTED":raise SystemExit(2)
if __name__=="__main__":main()
