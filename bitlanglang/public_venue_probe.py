#!/usr/bin/env python3
"""Read-only public crypto venue API comparison: OKX / Kraken / Coinbase.

NO Binance paper ledger access, API keys, account APIs or orders. This is
connectivity plus response-schema validation, NOT jurisdictional authorization,
liquidity equivalence, or proof of original Binance P2/P8 strategy parity.
Each venue uses its OWN market semantics. No cross-venue Mark/funding mixing.
"""
from __future__ import annotations
import argparse,datetime as dt,json,math,pathlib,urllib.error,urllib.parse,urllib.request

MAX_BYTES=8_000_000
UTC=dt.timezone.utc
DAY_MS=86400000
FIVE_MS=300000

def get_json(url,timeout=13):
    req=urllib.request.Request(url,headers={"User-Agent":"Bitlanglang-public-market-venue-probe/1.0",
                                            "Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as resp:
        if resp.status!=200:raise ValueError("HTTP_"+str(resp.status))
        data=resp.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise ValueError("OVERSIZED_PUBLIC_RESPONSE")
    return json.loads(data)

def category(exc):
    if isinstance(exc,urllib.error.HTTPError):
        return ("REGIONAL_OR_PROVIDER_RESTRICTION_HTTP_"+str(exc.code)
                if exc.code in (403,451) else "HTTP_"+str(exc.code))
    if isinstance(exc,urllib.error.URLError):return "NETWORK_OR_DNS_ERROR"
    if isinstance(exc,(TimeoutError,ConnectionError)):return "NETWORK_OR_DNS_ERROR"
    if isinstance(exc,(ValueError,TypeError,KeyError)):return "INVALID_PUBLIC_RESPONSE"
    return "PUBLIC_API_ERROR"

def finite_positive(value):
    number=float(value)
    if not math.isfinite(number) or number<=0:raise ValueError("INVALID_POSITIVE_PRICE")
    return number

def okx_data(payload):
    if not isinstance(payload,dict) or str(payload.get("code"))!="0":
        raise ValueError("OKX_PROVIDER_CODE_"+str(payload.get("code") if isinstance(payload,dict) else "NOT_OBJECT"))
    values=payload.get("data")
    if not isinstance(values,list) or not values:raise ValueError("OKX_EMPTY_DATA")
    return values

def okx_instruments(payload,kind):
    rows=okx_data(payload)
    if kind=="SPOT":
        usdt=sorted({r["instId"] for r in rows if r.get("instType")=="SPOT"
                     and r.get("quoteCcy")=="USDT" and r.get("state")=="live"})
        if "BTC-USDT" not in usdt or len(usdt)<20:raise ValueError("OKX_SPOT_USDT_TOO_SMALL")
        return {"live_usdt_spot_symbols":len(usdt),"contains_btc":True}
    usdt=sorted({r["instId"] for r in rows if r.get("instType")=="SWAP"
                 and r.get("settleCcy")=="USDT" and r.get("state")=="live"})
    if "BTC-USDT-SWAP" not in usdt:raise ValueError("OKX_BTC_USDT_SWAP_MISSING")
    return {"live_usdt_swaps":len(usdt),"contains_btc_swap":True}

def okx_candles(payload,interval,mark=False):
    rows=okx_data(payload)
    completed={}
    for row in rows:
        if not isinstance(row,list) or len(row)<(6 if mark else 9):
            raise ValueError("OKX_CANDLE_SCHEMA")
        ts=int(row[0])
        if ts%interval:raise ValueError("OKX_CANDLE_ALIGNMENT")
        op,hi,lo,close=map(finite_positive,row[1:5])
        if not lo<=min(op,close)<=max(op,close)<=hi:
            raise ValueError("OKX_INVALID_OHLC")
        if not mark and (not math.isfinite(float(row[5])) or float(row[5])<0):
            raise ValueError("OKX_INVALID_VOLUME")
        if str(row[5 if mark else 8])=="1":
            if ts in completed:raise ValueError("OKX_DUPLICATE_CLOSED_BAR")
            completed[ts]=close
    if not completed:raise ValueError("OKX_NO_COMPLETED_BARS")
    return {"closed_bar_count":len(completed),"latest_closed_bar_ms":max(completed),
            "latest_closed_price":completed[max(completed)]}

def okx_funding(payload):
    rows=okx_data(payload)
    settlements=[]
    for row in rows:
        ts=int(row["fundingTime"])
        raw=row.get("realizedRate")
        if raw in ("",None):
            raise ValueError("OKX_REALIZED_FUNDING_NOT_AVAILABLE")
        rate=float(raw)
        if not math.isfinite(rate) or abs(rate)>.20:
            raise ValueError("OKX_INVALID_REALIZED_FUNDING")
        settlements.append(ts)
    if len(set(settlements))!=len(settlements):
        raise ValueError("OKX_DUPLICATE_FUNDING_TIMESTAMP")
    return {"realized_funding_records":len(settlements),
            "latest_funding_time_ms":max(settlements)}

def okx_mark_now(payload):
    rows=okx_data(payload)
    found=[r for r in rows if r.get("instId")=="BTC-USDT-SWAP"]
    if len(found)!=1:raise ValueError("OKX_CURRENT_MARK_NOT_FOUND")
    return {"current_mark_price":finite_positive(found[0]["markPx"]),
            "mark_timestamp_ms":int(found[0]["ts"])}

def kraken_spot(payload):
    if not isinstance(payload,dict) or payload.get("error")!=[]:
        raise ValueError("KRAKEN_SPOT_API_ERROR")
    markets=payload.get("result")
    if not isinstance(markets,dict) or len(markets)<20:
        raise ValueError("KRAKEN_SPOT_MARKETS_MISSING")
    return {"spot_market_pairs":len(markets),
            "usdt_quote_pairs":sum(1 for r in markets.values()
                if isinstance(r,dict) and r.get("quote")=="USDT")}

def kraken_futures(payload):
    if not isinstance(payload,dict) or payload.get("result")!="success":
        raise ValueError("KRAKEN_FUTURES_INSTRUMENTS_UNAVAILABLE")
    values=payload.get("instruments")
    if not isinstance(values,list) or not values:
        raise ValueError("KRAKEN_NO_FUTURES_INSTRUMENTS")
    names=[x.get("symbol","") for x in values]
    btc_symbol="PF_XBTUSD" if "PF_XBTUSD" in names else None
    return {"futures_instruments":len(names),
            "btc_usd_perpetual_symbol":btc_symbol}

def kraken_candles(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("candles"),list):
        raise ValueError("KRAKEN_CANDLE_SCHEMA")
    values=payload["candles"]
    if not values:raise ValueError("KRAKEN_NO_CANDLES")
    good=0
    for x in values:
        ts=int(x["time"])
        if ts%FIVE_MS:raise ValueError("KRAKEN_CANDLE_ALIGNMENT")
        op=finite_positive(x["open"])
        hi=finite_positive(x["high"])
        lo=finite_positive(x["low"])
        c=finite_positive(x["close"])
        if not lo<=min(op,c)<=max(op,c)<=hi:raise ValueError("KRAKEN_BAD_OHLC")
        good+=1
    return {"candles_read":good}

def coinbase_products(payload):
    if not isinstance(payload,list) or len(payload)<20:
        raise ValueError("COINBASE_NO_SPOT_PRODUCTS")
    names={x.get("id") for x in payload if isinstance(x,dict)}
    if "BTC-USD" not in names:raise ValueError("COINBASE_BTC_USD_NOT_FOUND")
    return {"spot_products":len(names),"btc_usd":True,
            "usdt_spot_products":sum(1 for x in payload if x.get("quote_currency")=="USDT")}

def coinbase_candles(payload):
    if not isinstance(payload,list) or not payload:raise ValueError("COINBASE_EMPTY_CANDLES")
    complete=0
    for bar in payload:
        if not isinstance(bar,list) or len(bar)<6:raise ValueError("COINBASE_BAR_SCHEMA")
        ts,low,high,op,close,volume=bar[:6]
        ms=int(ts)*1000
        if ms%FIVE_MS:raise ValueError("COINBASE_5M_ALIGNMENT")
        lo=finite_positive(low);hi=finite_positive(high)
        o=finite_positive(op);c=finite_positive(close)
        if not lo<=min(o,c)<=max(o,c)<=hi or float(volume)<0:
            raise ValueError("COINBASE_INVALID_OHLCV")
        complete+=1
    return {"recent_5m_bars":complete}

def run(fetch=get_json,now=None):
    now=now or dt.datetime.now(UTC)
    base_okx="https://www.okx.com"
    cases=[
      ("okx","spot_universe",base_okx+"/api/v5/public/instruments?instType=SPOT",
       lambda x:okx_instruments(x,"SPOT"),True),
      ("okx","usdt_swap_universe",base_okx+"/api/v5/public/instruments?instType=SWAP",
       lambda x:okx_instruments(x,"SWAP"),True),
      ("okx","spot_utc_daily",base_okx+"/api/v5/market/candles?instId=BTC-USDT&bar=1Dutc&limit=4",
       lambda x:okx_candles(x,DAY_MS),True),
      ("okx","swap_trade_5m",base_okx+"/api/v5/market/candles?instId=BTC-USDT-SWAP&bar=5m&limit=8",
       lambda x:okx_candles(x,FIVE_MS),True),
      ("okx","swap_mark_5m",base_okx+"/api/v5/market/mark-price-candles?instId=BTC-USDT-SWAP&bar=5m&limit=8",
       lambda x:okx_candles(x,FIVE_MS,mark=True),True),
      ("okx","swap_mark_now",base_okx+"/api/v5/public/mark-price?instType=SWAP&instId=BTC-USDT-SWAP",
       okx_mark_now,True),
      ("okx","settled_funding",base_okx+"/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP&limit=5",
       okx_funding,True),
      ("kraken","spot_universe","https://api.kraken.com/0/public/AssetPairs",
       kraken_spot,False),
      ("kraken","futures_universe","https://futures.kraken.com/derivatives/api/v3/instruments",
       kraken_futures,False),
      ("kraken","swap_mark_5m","https://futures.kraken.com/api/charts/v1/mark/PF_XBTUSD/5m?count=10",
       kraken_candles,False),
      ("kraken","swap_trade_5m","https://futures.kraken.com/api/charts/v1/trade/PF_XBTUSD/5m?count=10",
       kraken_candles,False),
      ("coinbase","spot_universe","https://api.exchange.coinbase.com/products",
       coinbase_products,False),
      ("coinbase","spot_trade_5m","https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300",
       coinbase_candles,False),
    ]
    outcomes={}
    for venue,capability,url,parser,required in cases:
        entry={"status":"FAIL","mandatory_for_okx_shadow":required,
               "api_url":url,"no_auth_or_order":True}
        try:
            stats=parser(fetch(url))
            entry.update({"status":"PASS","evidence":stats})
        except Exception as e:
            entry["category"]=category(e)
            entry["error"]=type(e).__name__+": "+str(e)[:170]
        outcomes.setdefault(venue,{})[capability]=entry
    okx_ready=all(v["status"]=="PASS" for v in outcomes["okx"].values())
    return {"version":"bitlanglang-public-venues-preflight-v1",
            "checked_at_utc":now.isoformat(),
            "status":"OKX_FULL_PUBLIC_STACK_REACHABLE" if okx_ready else "NO_VERIFIED_OKX_FULL_STACK",
            "venues":outcomes,"okx_public_market_stack_reachable":okx_ready,
            "okx_p2_p8_strategy_parity_certified":False,
            "okx_90d_full_universe_rank_certified":False,
            "kraken_usdt_full_stack_certified":False,
            "coinbase_perpetual_mark_funding_certified":False,
            "cross_venue_spot_swap_mark_funding_mix_allowed":False,
            "original_binance_paper_state_unchanged":True,
            "live_order_or_account_access":False,
            "jurisdictional_service_eligibility_not_established":True,
            "no_auto_fallback_or_auto_resume":True}

def markdown(report):
    names={"okx":"OKX","kraken":"Kraken","coinbase":"Coinbase"}
    lines=["# Bit浪浪｜替代交易所公开API验收","",
           "验收时间（UTC）："+report["checked_at_utc"],
           "综合结论：**"+report["status"]+"**","",
           "|交易所|公开接口能力|结果|失败类别|",
           "|---|---|---|---|"]
    for venue,details in report["venues"].items():
        for name,value in details.items():
            lines.append("| "+names[venue]+" | "+name+" | "+value["status"]+" | "
                         +value.get("category","-")+" |")
    lines+=["","**仅验证公共 API 连通性及返回结构；不代表交易权限或原 Binance 策略的交易所级等价性。**",
            "OKX 是完整候选栈；Kraken 为部分合约/现货接口探测；Coinbase 仅现货数据探测。",
            "Binance 原有 P2/P8 模拟盘保持 HALTED；禁止跨交易所拼接 Spot/Swap/Mark/Funding，也不自动恢复交易。"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out-dir",default="bitlanglang/venue_probe_evidence")
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    report=run()
    (out/"venue_audit.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (out/"venue_audit.md").write_text(markdown(report),encoding="utf8")
    print("BITLANGLANG_PUBLIC_VENUES",report["status"],
          {k:sum(x["status"]=="PASS" for x in v.values()) for k,v in report["venues"].items()})
    return 0 if report["okx_public_market_stack_reachable"] else 3

if __name__=="__main__":raise SystemExit(main())
