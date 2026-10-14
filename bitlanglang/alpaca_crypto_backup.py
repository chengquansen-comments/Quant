#!/usr/bin/env python3
"""Alpaca crypto read-only SECONDARY market observability, NEVER P2 execution.

No Binance-equivalent top 10/USDT basis, USD-M Mark, or funding. Even with
complete Alpaca data this adapter must not emit executable Bit浪浪 entries.
"""
from __future__ import annotations
import datetime as dt
import json, os, pathlib, urllib.error, urllib.parse, urllib.request, time, math

BASE="https://data.alpaca.markets/v1beta3/crypto"
LOCATIONS=("us","us-1","eu-1")
SYMBOLS=("BTC/USD","ETH/USD")
DAY_MS=86400000
MAX_PAGES=20

def iso(t):
    return dt.datetime.fromtimestamp(t/1000,dt.timezone.utc).isoformat().replace("+00:00","Z")

def utc_ms(value):
    t=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("ALPACA_NAIVE_TIMESTAMP")
    return int(t.timestamp()*1000)

def request_json(url,headers=None,timeout=22):
    req=urllib.request.Request(url,headers=headers or {"User-Agent":"Bitlanglang-alpaca-observer/1.0"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        if response.status!=200:raise RuntimeError("ALPACA_HTTP_"+str(response.status))
        return json.load(response)

def closed_utc_bars(rows,now_ms,interval_ms):
    cutoff=now_ms//interval_ms*interval_ms
    out={}
    for x in rows:
        ts=utc_ms(x["t"])
        # Alpaca 1Day bars must begin 00:00 UTC (5Min at five-minute
        # boundaries). Never silently discard malformed completed bars:
        # doing so would turn duplicate/corrupt data into false completeness.
        if ts%interval_ms:raise RuntimeError("ALPACA_UNALIGNED_BAR")
        if ts>=cutoff:continue
        o,h,l,c,v=(float(x[k]) for k in ("o","h","l","c","v"))
        if not (all(math.isfinite(y) for y in (o,h,l,c,v))
                and 0<l<=min(o,c)<=max(o,c)<=h and v>=0):
            raise RuntimeError("ALPACA_BAD_OHLCV")
        if ts in out:raise RuntimeError("ALPACA_DUPLICATE_BAR")
        out[ts]={"t":ts,"o":o,"h":h,"l":l,"c":c,"v":v}
    return [out[k] for k in sorted(out)]

def fetch(loc="us",symbols=SYMBOLS,timeframe="1Day",days=115,now=None,request=request_json):
    if loc not in LOCATIONS:raise ValueError("ALPACA_LOCATION_NOT_ALLOWLISTED")
    if timeframe not in ("1Day","5Min"):raise ValueError("ALPACA_UNSUPPORTED_TIMEFRAME")
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("UTC_NOW_REQUIRED")
    now_ms=int(now.timestamp()*1000)
    start=(now-dt.timedelta(days=days)).isoformat().replace("+00:00","Z")
    end=now.isoformat().replace("+00:00","Z")
    headers={"User-Agent":"Bitlanglang-alpaca-observer/1.0"}
    # Historical crypto may be public. Credentials are optional; never persisted.
    key=os.environ.get("APCA_API_KEY_ID")
    secret=os.environ.get("APCA_API_SECRET_KEY")
    if key and secret:
        headers.update({"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
    collected={s:[] for s in symbols}
    token=None
    seen=set()
    for _ in range(MAX_PAGES):
        params={"symbols":",".join(symbols),"timeframe":timeframe,
                "start":start,"end":end,"limit":"10000"}
        if token:params["page_token"]=token
        url=BASE+"/"+loc+"/bars?"+urllib.parse.urlencode(params)
        body=request(url,headers=headers)
        if not isinstance(body,dict) or not isinstance(body.get("bars"),dict):
            raise RuntimeError("ALPACA_INVALID_RESPONSE")
        for symbol in symbols:
            rows=body["bars"].get(symbol,[])
            if not isinstance(rows,list):raise RuntimeError("ALPACA_NON_LIST_BARS")
            collected[symbol].extend(rows)
        nxt=body.get("next_page_token")
        if not nxt:break
        if nxt in seen:raise RuntimeError("ALPACA_PAGINATION_LOOP")
        seen.add(nxt);token=nxt
    else:raise RuntimeError("ALPACA_PAGINATION_LIMIT")
    width=DAY_MS if timeframe=="1Day" else 300000
    return {s:closed_utc_bars(collected[s],now_ms,width) for s in symbols}

def summarize(bars,loc="us",now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    today=dt.datetime.combine(now.date(),dt.time(),dt.timezone.utc)
    expected=int((today-dt.timedelta(days=1)).timestamp()*1000)
    result={"provider":"Alpaca","location":loc,"currency":"USD",
            "source_instrument":"SPOT_QUOTE_OR_TRADE_AGGREGATED",
            "not_binance_usdt_market":True,"not_usdm_mark_or_funding":True,
            "eligible_for_original_P2_ranking":False,
            "eligible_for_original_P2_paper_entry":False,
            "status":"INCOMPLETE","symbols":{},
            "observation_utc":now.isoformat(),"latest_closed_utc_day":iso(expected)}
    for symbol,series in bars.items():
        by={x["t"]:x for x in series}
        last=by.get(expected)
        prior=by.get(expected-DAY_MS)
        history=[by.get(expected-i*DAY_MS) for i in range(89,-1,-1)]
        complete=all(history)
        status="PASS" if complete else ("PARTIAL_LATEST" if last and prior else "MISSING_OR_STALE")
        row={"status":status,"bars":len(series),
             "latest_utc_close":last["c"] if last else None,
             "return_1d_pct":round(100*(last["c"]/prior["c"]-1),4) if last and prior else None,
             "has_90_contiguous_closed_utc_days":bool(complete)}
        if complete:
            closes=[b["c"] for b in history]
            row["return_7d_pct"]=round(100*(closes[-1]/closes[-8]-1),4)
            row["sma20"]=round(sum(closes[-20:])/20,8)
            row["drawdown_from_90d_high_pct"]=round(100*(closes[-1]/max(b["h"] for b in history)-1),4)
            row["price_above_sma20"]=closes[-1]>row["sma20"]
        result["symbols"][symbol]=row
    result["status"]="PASS_MONITORING_ONLY" if all(
        result["symbols"].get(s,{}).get("status")=="PASS" for s in SYMBOLS
    ) else "INCOMPLETE_NO_TRADE"
    return result

def markdown(report,error=None):
    lines=["# Bit浪浪｜Alpaca 加密行情备用监测","",
           "**监测专用；不提供 P2/P8 买卖指令，不参与 Binance 合约模拟撮合。**","",
           "- 数据源：Alpaca Crypto "+report["location"]+"（USD）",
           "- 查询时间（UTC）："+report["observation_utc"],
           "- 最近日线（UTC）："+report["latest_closed_utc_day"],
           "- 结果："+report["status"],
           "- 数据口径：Alpaca 加密聚合K线，可能包含报价中间价；非 Binance USDT 现货。",
           "- Binance 原始全市场涨幅榜、三项龙头准入、5m合约确认、Mark止损、Funding：**不可由本备用源验证**。",
           ""]
    if error:lines+=["错误："+str(error)[:250],""]
    lines+=["| 币种 | 90根连续日K | 收盘USD | UTC日涨幅 | 7日涨幅 | 20日均线 | 距90日高点 |",
            "|---|---|---:|---:|---:|---:|---:|"]
    for symbol,row in sorted(report["symbols"].items()):
        def fmt(k,suffix=""):
            v=row.get(k)
            return "-" if v is None else str(v)+suffix
        lines.append("| "+" | ".join((symbol,row["status"],fmt("latest_utc_close"),
                                      fmt("return_1d_pct","%"),fmt("return_7d_pct","%"),
                                      fmt("sma20"),fmt("drawdown_from_90d_high_pct","%")))+" |")
    lines+=["","**交易结论：NO TRADE / Alpaca 只用于观察，绝不代替 Binance 合约风控。**"]
    return "\n".join(lines)+"\n"

def main():
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--location",choices=LOCATIONS,default=os.getenv("ALPACA_CRYPTO_LOCATION","us"))
    p.add_argument("--output-dir",default="bitlanglang/alpaca_backup")
    args=p.parse_args()
    now=dt.datetime.now(dt.timezone.utc)
    d=pathlib.Path(args.output_dir);d.mkdir(parents=True,exist_ok=True)
    error=None
    try:report=summarize(fetch(args.location,now=now),args.location,now)
    except Exception as exc:
        error=type(exc).__name__+": "+str(exc)[:250]
        report=summarize({},args.location,now)
    report["error"]=error
    (d/"alpaca_crypto_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (d/"alpaca_crypto_daily.md").write_text(markdown(report,error),encoding="utf8")
    print("BITLANGLANG_ALPACA_CRYPTO",report["status"],error or "")
    raise SystemExit(0 if report["status"]=="PASS_MONITORING_ONLY" else 3)

if __name__=="__main__":main()
