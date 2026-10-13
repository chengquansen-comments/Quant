#!/usr/bin/env python3
"""Binance Vision USD-M MONTHLY funding-rate archival proof (research only).

A fundingRate archive may include records after delisting and may not match
current REST metadata. Never assume an 8h constant schedule, a live rate, or
that any archive record constitutes a real account settlement.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,hashlib,io,json,math,pathlib,re,urllib.parse,zipfile
import binance_archive_audit as archive

FUNDING_LIMIT=30000
SYMBOLS=("BTCUSDT","ETHUSDT")

def month_path(symbol,month):
    if not archive.valid_symbol(symbol):
        raise ValueError("BAD_FUNDING_SYMBOL")
    dt.datetime.strptime(month,"%Y-%m")
    name=f"{symbol}-fundingRate-{month}.zip"
    return ("data/futures/um/monthly/fundingRate/"
            +urllib.parse.quote(symbol,safe="")+"/"
            +urllib.parse.quote(name,safe="")),name

def parse_month(raw,month):
    begin=dt.datetime.strptime(month,"%Y-%m").replace(tzinfo=dt.timezone.utc)
    end=dt.datetime(begin.year+(begin.month==12),begin.month%12+1,1,tzinfo=dt.timezone.utc)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        csvs=[f for f in z.infolist() if f.filename.endswith(".csv") and not f.is_dir()]
        if len(csvs)!=1 or csvs[0].file_size>12_000_000:raise ValueError("FUNDING_ZIP_STRUCTURE")
        with z.open(csvs[0]) as f:
            reader=csv.reader(io.TextIOWrapper(f,encoding="utf-8-sig"))
            rows=list(reader)
    if not rows or len(rows)>FUNDING_LIMIT:raise ValueError("FUNDING_ROWS_BOUNDS")
    header=[x.strip().lower() for x in rows[0]]
    if "calc_time" in header and "last_funding_rate" in header:
        tix=header.index("calc_time");rix=header.index("last_funding_rate")
        ix=header.index("funding_interval_hours") if "funding_interval_hours" in header else None
        data=rows[1:]
    elif "fundingtime" in header and "fundingrate" in header:
        tix=header.index("fundingtime");rix=header.index("fundingrate")
        ix=None;data=rows[1:]
    else:
        raise ValueError("UNKNOWN_FUNDING_SCHEMA_"+",".join(header[:8])[:150])
    events=[];seen=set();intervals=set()
    for row in data:
        if not row:continue
        if len(row)<=max(tix,rix,ix or 0):raise ValueError("SHORT_FUNDING_ROW")
        ts=int(row[tix]);rate=float(row[rix])
        if ts in seen or not int(begin.timestamp()*1000)<=ts<int(end.timestamp()*1000):
            raise ValueError("DUPLICATE_OR_OUT_OF_MONTH_FUNDING_TS")
        if not math.isfinite(rate) or abs(rate)>.20:raise ValueError("INVALID_FUNDING_RATE")
        if ix is not None:
            interval=float(row[ix])
            if not math.isfinite(interval) or not 0<interval<=24:
                raise ValueError("INVALID_REPORTED_FUNDING_INTERVAL")
            intervals.add(interval)
        seen.add(ts);events.append((ts,rate))
    if len(events)<1:raise ValueError("EMPTY_FUNDING_HISTORY")
    events.sort()
    return {"rows":len(events),"first_ts_ms":events[0][0],"last_ts_ms":events[-1][0],
            "schema_header":header,"reported_interval_hours":sorted(intervals),
            "min_rate":min(x[1] for x in events),"max_rate":max(x[1] for x in events),
            "timestamps_unique":True,"non_uniform_intervals_allowed":True}

def audit(month,symbols=SYMBOLS,download=archive.retrieve):
    start=dt.datetime.strptime(month,"%Y-%m").replace(tzinfo=dt.timezone.utc)
    today=dt.datetime.now(dt.timezone.utc)
    if (start.year,start.month)>=(today.year,today.month):
        raise ValueError("MONTHLY_ARCHIVE_NOT_CLOSED")
    files=[]
    for symbol in symbols:
        path,name=month_path(symbol,month);url=archive.BASE+path
        rec={"symbol":symbol,"month_utc":month,"archive_url":url,"status":"FAIL"}
        try:
            zipped=download(url)
            manifest=download(url+".CHECKSUM")
            rec["zip_sha256"]=archive.verify_checksum(zipped,manifest,name)
            rec["evidence"]=parse_month(zipped,month)
            rec["status"]="PASS"
        except Exception as exc:
            rec["error_category"]=archive.categorize_error(exc)
            rec["error"]=type(exc).__name__+": "+str(exc)[:180]
        files.append(rec)
    return {"version":"usdm-monthly-funding-audit-v1","month_utc":month,
            "source":"BINANCE_VISION_MONTHLY_FUNDING_RATE_ARCHIVE",
            "status":"PASS_HISTORICAL_FUNDING_ONLY" if all(x["status"]=="PASS" for x in files) else "INCOMPLETE",
            "files":files,"eligible_for_live_paper_execution":False,
            "never_assume_constant_8h_funding_interval":True,
            "does_not_prove_any_account_specific_funding_payment":True,
            "historical_symbol_reuse_and_post_delisting_records_require_independent_checks":True}

def markdown(report):
    rows=["# Bit浪浪｜USD-M Funding 历史档案核验","",
          "- 月份（UTC）："+report["month_utc"],
          "- 结果：**"+report["status"]+"**","",
          "|符号|状态|Funding事件数|实际报告的结算间隔|错误|",
          "|---|---|---:|---|---|"]
    for x in report["files"]:
        e=x.get("evidence",{})
        rows.append("| "+" | ".join((x["symbol"],x["status"],str(e.get("rows","-")),
                  str(e.get("reported_interval_hours","-")),x.get("error_category","-")))+" |")
    rows+=["","**仅供历史研究。不得作为当前 Funding、账户付款凭证或实时 P8 模拟盘风控数据。**"]
    return "\n".join(rows)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--month",default=(dt.datetime.now(dt.timezone.utc).date().replace(day=1)-dt.timedelta(days=1)).strftime("%Y-%m"))
    p.add_argument("--out-dir",default="bitlanglang/funding_evidence")
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    try:rep=audit(args.month)
    except Exception as exc:
        rep={"version":"usdm-monthly-funding-audit-v1","month_utc":args.month,"status":"INCOMPLETE",
             "error":type(exc).__name__+": "+str(exc)[:200],"files":[],
             "eligible_for_live_paper_execution":False}
    (out/"funding_audit.json").write_text(json.dumps(rep,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (out/"funding_audit.md").write_text(markdown(rep),encoding="utf-8")
    print("BITLANGLANG_USDM_MONTHLY_FUNDING",rep["status"],args.month)
    raise SystemExit(0 if rep["status"]=="PASS_HISTORICAL_FUNDING_ONLY" else 3)

if __name__=="__main__":main()
