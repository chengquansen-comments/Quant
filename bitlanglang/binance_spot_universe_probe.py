#!/usr/bin/env python3
"""Historical spot-USDT archive coverage pilot, observational only.

The Binance public market-data exchangeInfo endpoint is a CURRENT trading
universe, not a point-in-time historical universe. This tool records that
distinction and NEVER emits an original-P2-certified rank or paper orders.
Daily ZIPs are read only from official Binance Vision, with ZIP SHA256 and
exact one-bar-per-UTC-day integrity checks shared with the accepted adapter.
"""
from __future__ import annotations
import argparse,datetime as dt,hashlib,json,pathlib,urllib.request
import binance_archive_audit as archive

EXCHANGE_INFO_URL="https://data-api.binance.vision/api/v3/exchangeInfo"
MAX_BATCH_SIZE=40
MIN_UNIVERSE=80

def json_fetch(url,timeout=25):
    req=urllib.request.Request(url,headers={"User-Agent":"bitlanglang-universe-observer/1.0"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        if response.status!=200:raise RuntimeError("SPOT_EXCHANGE_INFO_HTTP_"+str(response.status))
        return json.load(response)

def current_spot_universe(info):
    if not isinstance(info,dict) or not isinstance(info.get("symbols"),list):
        raise ValueError("INVALID_EXCHANGE_INFO_RESPONSE")
    selected=[]
    seen=set()
    for row in info["symbols"]:
        if not isinstance(row,dict):raise ValueError("INVALID_EXCHANGE_INFO_SYMBOL")
        if row.get("quoteAsset")!="USDT" or row.get("status")!="TRADING" or row.get("isSpotTradingAllowed",True) is False:
            continue
        name=row.get("symbol")
        if not isinstance(name,str) or not name.endswith("USDT"):
            raise ValueError("INVALID_EXCHANGE_INFO_TRADING_PAIR")
        # Real Binance SPOT symbols may be Unicode (e.g. 币安人生USDT).
        # Fail on UNSAFE path characters, but do not silently drop a market.
        if not archive.valid_symbol(name):
            raise ValueError("INVALID_EXCHANGE_INFO_SYMBOL_NAME_"+repr(name[:48]))
        if name in seen:raise ValueError("DUPLICATE_EXCHANGE_INFO_SYMBOL")
        seen.add(name);selected.append(name)
    selected.sort()
    if len(selected)<MIN_UNIVERSE or "BTCUSDT" not in seen:
        raise ValueError("CURRENT_SPOT_USDT_UNIVERSE_SUSPICIOUSLY_SMALL")
    return selected

def archive_close(symbol,date,download):
    path,name=archive.path_for("spot","spot","klines","1d",symbol,date)
    url=archive.BASE+path
    checksum=download(url+".CHECKSUM")
    raw=download(url)
    digest=archive.verify_checksum(raw,checksum,name)
    bars=[]
    evidence=archive.parse_candles(raw,"spot",date,"1d",bars_out=bars)
    if len(bars)!=1:raise ValueError("NOT_ONE_COMPLETE_DAILY_BAR")
    return {"day":date,"close":bars[0]["c"],"open_time_ms":bars[0]["t"],
            "zip_sha256":digest,"bars":evidence["bars"]}

def probe(day,batch_index=0,batch_size=20,info_get=json_fetch,download=archive.retrieve,now=None):
    if batch_size<1 or batch_size>MAX_BATCH_SIZE:raise ValueError("BATCH_SIZE_OUT_OF_RANGE")
    if batch_index<0:raise ValueError("NEGATIVE_BATCH_INDEX")
    current=now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:raise ValueError("UTC_CLOCK_REQUIRED")
    target=dt.date.fromisoformat(day)
    if target>=current.date()-dt.timedelta(days=1):
        raise ValueError("ARCHIVE_PUBLICATION_BUFFER_REQUIRED")
    symbols=current_spot_universe(info_get(EXCHANGE_INFO_URL))
    signature=hashlib.sha256(("\n".join(symbols)+"\n").encode()).hexdigest()
    # UTC date partition for two *completed* daily candles.
    previous=(target-dt.timedelta(days=1)).isoformat()
    chosen=symbols[batch_index*batch_size:(batch_index+1)*batch_size]
    if not chosen:raise ValueError("BATCH_INDEX_OUTSIDE_UNIVERSE")
    records=[]
    for symbol in chosen:
        rec={"symbol":symbol,"status":"FAIL","date_utc":day}
        try:
            prior=archive_close(symbol,previous,download)
            latest=archive_close(symbol,day,download)
            rec.update({"status":"PASS","previous":prior,"latest":latest,
                        "close_to_close_return_pct":round(100*(latest["close"]/prior["close"]-1),8)})
        except Exception as exc:
            rec["error_category"]=archive.categorize_error(exc)
            rec["error"]=type(exc).__name__+": "+str(exc)[:180]
        records.append(rec)
    good=sum(x["status"]=="PASS" for x in records)
    return {"version":"spot-usdt-history-pilot-v1","date_utc":day,"previous_date_utc":previous,
            "observed_at_utc":current.isoformat(),"universe_source":"CURRENT_BINANCE_SPOT_EXCHANGE_INFO_NOT_HISTORICAL",
            "universe_sha256":signature,"current_spot_usdt_count":len(symbols),
            "current_spot_usdt_symbols":symbols,"batch_index":batch_index,
            "batch_size":batch_size,"batch_symbols":chosen,"batch_pass":good,
            "batch_total":len(chosen),"status":"PILOT_PASS" if good==len(chosen) else "PILOT_INCOMPLETE",
            "records":records,"historical_point_in_time_universe_certified":False,
            "original_P2_full_market_rank_certified":False,
            "eligible_for_live_paper_entries":False,"cannot_infer_absent_history_means_delisted":True,
            "no_interpolation_or_cross_exchange_substitution":True}

def markdown(report):
    lines=["# Bit浪浪｜官方 USDT 现货历史覆盖分批审计","",
           "- UTC历史日："+report["date_utc"],
           "- 当前 exchangeInfo 币种总数："+str(report["current_spot_usdt_count"]),
           "- 当前币种清单 SHA-256："+report["universe_sha256"],
           "- 批次："+str(report["batch_index"])+" / 批量："+str(report["batch_size"]),
           "- 本批双日K完整："+str(report["batch_pass"])+"/"+str(report["batch_total"]),
           "- 结论：**"+report["status"]+"**","",
           "**严格限制：当前交易对清单不是历史时点全市场清单；不输出正式 P2 前十、不产生任何交易信号。**","",
           "|币种|前日收盘|当日收盘|涨幅|校验|错误|",
           "|---|---:|---:|---:|---|---|"]
    for r in report["records"]:
        p=r.get("previous",{});c=r.get("latest",{})
        lines.append("| "+" | ".join((r["symbol"],str(p.get("close","-")),str(c.get("close","-")),
                     str(r.get("close_to_close_return_pct","-")),r["status"],
                     r.get("error_category","-")))+" |")
    lines+=["","数据来源：Binance 官方日级 ZIP + .CHECKSUM，UTC 连续两个已收盘日。",
            "任何404、单日K缺失、SHA256错误或现货币种历史成员不明均不得标记为正式 P2 全市场覆盖。"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--day",default=(dt.datetime.now(dt.timezone.utc).date()-dt.timedelta(days=3)).isoformat())
    p.add_argument("--batch-index",type=int,default=0)
    p.add_argument("--batch-size",type=int,default=20)
    p.add_argument("--out-dir",default="bitlanglang/spot_universe_evidence")
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    try: report=probe(args.day,args.batch_index,args.batch_size)
    except Exception as exc:
        report={"version":"spot-usdt-history-pilot-v1","date_utc":args.day,"batch_index":args.batch_index,
                "batch_size":args.batch_size,"status":"SOURCE_OR_CONFIG_FAILURE",
                "error_category":archive.categorize_error(exc),
                "error":type(exc).__name__+": "+str(exc)[:180],
                "historical_point_in_time_universe_certified":False,
                "original_P2_full_market_rank_certified":False,
                "eligible_for_live_paper_entries":False}
    (out/"universe_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"universe_audit.md").write_text(markdown(report) if "records" in report
          else "# Bit浪浪｜USDT 历史覆盖探测失败\n\n"+str(report.get("error",""))+"\n",encoding="utf-8")
    print("BITLANGLANG_SPOT_USDT_HISTORICAL_PILOT",report["status"],
          report.get("batch_pass",0),"/",report.get("batch_total",0),
          report.get("error",""))
    raise SystemExit(0 if report["status"]=="PILOT_PASS" else 3)

if __name__=="__main__":main()
