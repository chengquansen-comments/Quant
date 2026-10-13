#!/usr/bin/env python3
"""Binance OFFICIAL archive audit; history-only, no orders or live paper signals.

Archives are daily ZIPs with sibling .CHECKSUM. Checksums validate file bytes,
not missing candles: exact UTC cadence is independently checked. 2025+ Spot
archive timestamps are microseconds; USD-M timestamps normally milliseconds.
"""
from __future__ import annotations
import argparse,csv,datetime as dt,gzip,hashlib,io,json,math,pathlib,re,urllib.error,urllib.parse,urllib.request,zipfile

BASE="https://data.binance.vision/"
DAY_MS=86400000
STREAMS=(("spot","spot","klines","1d"),("usdm","futures/um","klines","5m"),
         ("mark","futures/um","markPriceKlines","5m"))
SYMBOLS=("BTCUSDT","ETHUSDT")
MAX_ZIP_BYTES=15_000_000
MAX_ROWS=2000

def valid_symbol(symbol):
    # Binance spot has official Unicode asset symbols. Do not silently drop
    # actual assets; exclude separators, control/space and unsafe path parts.
    return (isinstance(symbol,str) and symbol.endswith("USDT")
            and 1<=len(symbol[:-4])<=40
            and not any(c in "/\\\\?#%" or c.isspace() or ord(c)<32 or ord(c)==127
                        for c in symbol))

def path_for(label,market,family,interval,symbol,date):
    if not valid_symbol(symbol):raise ValueError("UNSAFE_ARCHIVE_SYMBOL")
    name=f"{symbol}-{interval}-{date}.zip"
    # Percent-encode BOTH path directory and filename; returned manifest name
    # stays in the official original Unicode spelling for SHA256 verification.
    encoded=urllib.parse.quote(symbol,safe="")
    basename=urllib.parse.quote(name,safe="")
    path=f"data/{market}/daily/{family}/{encoded}/{interval}/{basename}"
    return path,name

def retrieve(url,timeout=24):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Bitlanglang-archive-verifier/1.0"}),timeout=timeout) as resp:
        if resp.status!=200:raise RuntimeError(f"HTTP_{resp.status}")
        data=resp.read(MAX_ZIP_BYTES+1)
        if len(data)>MAX_ZIP_BYTES:raise RuntimeError("OVERSIZED_ARCHIVE_OR_CHECKSUM")
        return data

def verify_checksum(raw,checksum,name):
    text=checksum.decode("utf-8-sig","replace").strip()
    match=re.fullmatch(r"([a-fA-F0-9]{64})\s+\*?([^\s/]+)",text)
    if not match or match.group(2)!=name:
        raise ValueError("INVALID_OR_MISMATCHED_CHECKSUM_MANIFEST")
    digest=hashlib.sha256(raw).hexdigest()
    if digest.lower()!=match.group(1).lower():
        raise ValueError("SHA256_ARCHIVE_MISMATCH")
    return digest

def parse_candles(raw,label,date,interval,bars_out=None):
    expected_day=dt.date.fromisoformat(date)
    unit=DAY_MS if interval=="1d" else 300000
    begin=int(dt.datetime.combine(expected_day,dt.time(),dt.timezone.utc).timestamp()*1000)
    expected=DAY_MS//unit
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members=[i for i in archive.infolist() if i.filename.endswith(".csv") and not i.is_dir()]
        if len(members)!=1 or members[0].file_size>8_000_000:
            raise ValueError("UNSAFE_ARCHIVE_STRUCTURE")
        with archive.open(members[0]) as f:
            rows=list(csv.reader(io.TextIOWrapper(f,encoding="utf-8-sig")))
    if len(rows)>MAX_ROWS:raise ValueError("TOO_MANY_CANDLES")
    out={}
    for row in rows:
        if not row:continue
        try: ts=int(row[0])
        except (ValueError,IndexError):
            if row[0].strip().lower() in ("open time","open_time","opentime"):continue
            raise ValueError("BAD_TIMESTAMP_OR_HEADER")
        # Binance spot 2025+ public archives switch to microseconds.
        if ts>10**14:ts//=1000
        if len(row)<6:raise ValueError("SHORT_CANDLE_ROW")
        o,h,l,c,v=map(float,row[1:6])
        if not (all(math.isfinite(x) for x in (o,h,l,c,v))
                and 0<l<=min(o,c)<=max(o,c)<=h and v>=0):
            raise ValueError("INVALID_OHLCV")
        if ts in out:raise ValueError("DUPLICATE_CANDLE_TIMESTAMP")
        out[ts]={"t":ts,"o":o,"h":h,"l":l,"c":c,"v":v}
    missing=[begin+i*unit for i in range(expected) if begin+i*unit not in out]
    extra=[t for t in out if t<begin or t>=begin+DAY_MS or (t-begin)%unit]
    if missing or extra or len(out)!=expected:
        raise ValueError(f"CANDLE_CADENCE_INVALID expected={expected} actual={len(out)} missing={len(missing)} extra={len(extra)}")
    if bars_out is not None: bars_out.extend(out[k] for k in sorted(out))
    return {"bars":len(out),"first_utc":dt.datetime.fromtimestamp(min(out)/1000,dt.timezone.utc).isoformat(),
            "last_utc":dt.datetime.fromtimestamp(max(out)/1000,dt.timezone.utc).isoformat(),
            "last_close":out[max(out)]["c"]}

def categorize_error(exc):
    """Coarse source-failure class. 451 is not interchangeable with 404."""
    if isinstance(exc,urllib.error.HTTPError):
        if exc.code==451:return "LEGAL_RESTRICTION_HTTP451"
        if exc.code==403:return "ACCESS_DENIED_HTTP403"
        if exc.code==404:return "ARCHIVE_NOT_PUBLISHED_OR_MISSING_HTTP404"
        if exc.code==429:return "RATE_LIMIT_HTTP429"
        return "PROVIDER_HTTP_FAILURE"
    if isinstance(exc,urllib.error.URLError):
        return "NETWORK_OR_DNS_FAILURE"
    if isinstance(exc,(TimeoutError,ConnectionError)):
        return "NETWORK_OR_DNS_FAILURE"
    if isinstance(exc,(zipfile.BadZipFile,EOFError)):
        return "ARCHIVE_CORRUPT"
    msg=str(exc)
    if "SHA256_" in msg:return "ARCHIVE_SHA256_MISMATCH"
    if "CHECKSUM" in msg:return "CHECKSUM_MANIFEST_FAILURE"
    if "CANDLE" in msg or "OHLCV" in msg or "TIMESTAMP" in msg or "ROWS" in msg:
        return "HISTORICAL_CANDLE_DATA_FAILURE"
    return "ARCHIVE_READ_OR_PARSE_FAILURE"

def write_verified_candles(dest,candles):
    """Deterministic gzip CSV, emitted ONLY after SHA256 and cadence validation."""
    dest=pathlib.Path(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.with_suffix(dest.suffix+".tmp")
    try:
        with temp.open("wb") as sink:
            with gzip.GzipFile(filename="",mode="wb",fileobj=sink,mtime=0) as packed:
                with io.TextIOWrapper(packed,encoding="utf-8",newline="") as stream:
                    writer=csv.writer(stream,lineterminator="\n")
                    writer.writerow(("open_time_ms","open","high","low","close","volume"))
                    for candle in candles:
                        writer.writerow((candle["t"],candle["o"],candle["h"],candle["l"],candle["c"],candle["v"]))
        # Fail closed if the export cannot be losslessly read back. A valid
        # upstream ZIP hash must never certify a broken local CSV representation.
        with gzip.open(temp,"rt",encoding="utf-8",newline="") as source:
            records=list(csv.reader(source))
        headers=["open_time_ms","open","high","low","close","volume"]
        if len(records)!=len(candles)+1 or records[0]!=headers:
            raise ValueError("VERIFIED_BAR_EXPORT_ROUNDTRIP_FAILURE")
        for row,candle in zip(records[1:],candles):
            if len(row)!=6 or int(row[0])!=candle["t"] or any(
                float(row[i])!=candle[k] for i,k in enumerate(("o","h","l","c","v"),start=1)
            ):
                raise ValueError("VERIFIED_BAR_EXPORT_ROUNDTRIP_FAILURE")
        temp.replace(dest)
        return hashlib.sha256(dest.read_bytes()).hexdigest()
    finally:
        temp.unlink(missing_ok=True)

def inspect(date,symbols=SYMBOLS,download=retrieve,verified_dir=None):
    target=dt.date.fromisoformat(date)
    if target>=dt.datetime.now(dt.timezone.utc).date():
        raise ValueError("ONLY_CLOSED_PAST_UTC_DAYS")
    files=[]
    for symbol in symbols:
        if not valid_symbol(symbol):
            raise ValueError("INVALID_SYMBOL")
        for label,market,family,interval in STREAMS:
            path,name=path_for(label,market,family,interval,symbol,date)
            url=BASE+path
            entry={"symbol":symbol,"stream":label,"date_utc":date,"archive_url":url,
                   "checksum_url":url+".CHECKSUM","status":"FAIL"}
            try:
                checksum=download(url+".CHECKSUM")
                raw=download(url)
                entry["sha256"]=verify_checksum(raw,checksum,name)
                candles=[] if verified_dir is not None else None
                entry["evidence"]=parse_candles(raw,label,date,interval,bars_out=candles)
                if candles is not None:
                    verified_name=f"{symbol}_{label}_{interval}_{date}.csv.gz"
                    verified_path=pathlib.Path(verified_dir)/verified_name
                    entry["verified_bars_sha256"]=write_verified_candles(verified_path,candles)
                    entry["verified_bars_file"]="verified_bars/"+verified_name
                entry["status"]="PASS"
            except Exception as exc:
                entry["error_category"]=categorize_error(exc)
                entry["error"]=type(exc).__name__+": "+str(exc)[:180]
            files.append(entry)
    categories=sorted({x["error_category"] for x in files if "error_category" in x})
    return {"version":"archive-audit-v2","day_utc":date,
            "failed_categories":categories,
            "per_stream_pass_counts":{name:sum(x["status"]=="PASS" and x["stream"]==name for x in files)
                                      for name,_,_,_ in STREAMS},
            "source":"Binance official daily ZIP and corresponding CHECKSUM",
            "status":"PASS_ARCHIVE_HISTORY_ONLY" if all(x["status"]=="PASS" for x in files)
                    else "INCOMPLETE_OR_UNAVAILABLE",
            "files":files,"usable_for_realtime_paper_entry":False,
            "usable_as_complete_p2_spot_market_rank":False,
            "covers_current_usdm_mark_and_funding":False,
            "never_interpolate_or_guess_missing_bars":True,
            "verified_bars_generated_only_after_all_local_file_checks":True}

def markdown(report):
    lines=["# Bit浪浪｜Binance 官方历史数据可用性日报","",
           f"已收盘UTC历史日期：{report['day_utc']}",
           f"状态：**{report['status']}**","",
           "| 币种 | 数据 | ZIP校验+完整K线 | 根K数 | 失败类别 | 错误 |",
           "|---|---|---|---:|---|---|"]
    for row in report["files"]:
        lines.append(f"| {row['symbol']} | {row['stream']} | {row['status']} | "
                     f"{row.get('evidence',{}).get('bars','-')} | {row.get('error_category','-')} | {row.get('error','-')} |")
    lines+=["","已校验的历史K线导出为 CSV.GZ，附每个导出文件的 SHA-256；仅供离线研究，禁止用于补录模拟交易。", "","**限定范围：历史档案；不含当前5分钟K线、实时报价、实时Mark或最新Funding。**",
            "BTC/ETH文件通过也不代表全市场历史选币池完整。原 P2/P8 交易账户保持熔断，不允许用档案模拟当时未曾发生的实时下单。",
            "","每个ZIP必须通过其官方CHECKSUM和完整UTC间隔校验；缺失数据不补零、不插值、不使用别的交易所价格。"]
    return "\n".join(lines)+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--day",default=(dt.datetime.now(dt.timezone.utc).date()-dt.timedelta(days=3)).isoformat())
    p.add_argument("--out-dir",default="bitlanglang/archive_evidence")
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    report=inspect(args.day,verified_dir=out/"verified_bars")
    (out/"archive_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    (out/"archive_audit.md").write_text(markdown(report),encoding="utf8")
    print("BINANCE_OFFICIAL_ARCHIVE",report["status"],args.day)
    raise SystemExit(0 if report["status"]=="PASS_ARCHIVE_HISTORY_ONLY" else 3)

if __name__=="__main__":main()
