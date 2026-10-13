#!/usr/bin/env python3
"""Bitlanglang historical USDT archive coverage / PIT ranking research ONLY.

Reads the immutable-by-hash 760-symbol Binance Vision S3 catalog, not
today's exchangeInfo; runs one bounded, parallel shard per GitHub matrix job.
404 counts as a provable missing day ONLY if both its ZIP and CHECKSUM return
404. Any one-sided 404, HTTP451, source timeout, or corrupt data FAILS CLOSED.
Merging invokes frozen historical_pit_universe_v1.reconstruct() unchanged.
The resulting top-10 is observational until genuine PIT listing/trading state
and 90-day leader history are independently established. NO TRADES.
"""
from __future__ import annotations
import argparse, concurrent.futures, datetime as dt, hashlib, json, pathlib
import urllib.error
import binance_archive_audit as archive

MAX_WORKERS = 6
BATCH_SIZE = 20
BATCHES_PER_SHARD = 5
PROVENANCE = "BINANCE_VISION_S3_EVER_ARCHIVED_USDT_NOT_PIT_ACTIVE"
VERSION = "bitlanglang-archived-usdt-pit-shard-v1"

def catalog_roster(catalog):
    if (catalog.get("status")!="PASS_OFFICIAL_ARCHIVE_CATALOG_ONLY"
        or not catalog.get("source_prefix","").startswith("data/spot/")):
        raise ValueError("UNVERIFIED_OFFICIAL_SPOT_CATALOG")
    symbols=catalog.get("archived_usdt_symbols")
    if (not isinstance(symbols,list) or len(symbols)<300
        or len(symbols)!=catalog.get("archived_usdt_total_count")
        or symbols!=sorted(set(symbols))
        or "BTCUSDT" not in symbols
        or any(not archive.valid_symbol(x) for x in symbols)):
        raise ValueError("INVALID_OR_INCOMPLETE_HISTORICAL_ROSTER")
    digest=hashlib.sha256(("\n".join(symbols)+"\n").encode()).hexdigest()
    return symbols,digest

def audited_day(symbol,day,download):
    """Return a verified closed-day candle, or explicit double-404 absence."""
    path,name=archive.path_for("spot","spot","klines","1d",symbol,day)
    url=archive.BASE+path
    try:
        check=download(url+".CHECKSUM")
    except urllib.error.HTTPError as e:
        if e.code!=404:raise
        # Only a double 404 is an observed unavailable archive day.
        try:download(url)
        except urllib.error.HTTPError as x:
            if x.code==404:return {"status":"BOTH_ZIP_AND_CHECKSUM_404"}
            raise
        raise ValueError("CHECKSUM_404_BUT_ARCHIVE_EXISTS")
    data=download(url)  # If ZIP is 404 while CHECKSUM exists, this MUST error.
    sha=archive.verify_checksum(data,check,name)
    bars=[]
    evidence=archive.parse_candles(data,"spot",day,"1d",bars_out=bars)
    if len(bars)!=1:raise ValueError("DAY_NOT_EXACTLY_ONE_BAR")
    candle=bars[0]
    return {"status":"PASS","archive_sha256":sha,"open_time_ms":candle["t"],
            "close":candle["c"],"candle":candle,"observed_bars":evidence["bars"]}

def scan_symbol(symbol,previous,day,download):
    record={"symbol":symbol,"status":"ERROR"}
    try:
        first=audited_day(symbol,previous,download)
        latest=audited_day(symbol,day,download)
        record.update({"previous":first,"latest":latest})
        if first["status"]=="PASS" and latest["status"]=="PASS":
            record["status"]="TWO_VERIFIED_CLOSED_DAYS"
            record["close_to_close_return_pct"]=round(
                100*(latest["close"]/first["close"]-1),8)
        else:
            record["status"]="OFFICIAL_ARCHIVE_DAY_ABSENT"
            record["missing_archive_days"]=[
                date for date,item in ((previous,first),(day,latest))
                if item["status"]!="PASS"
            ]
    except Exception as e:
        record.update({"error_category":archive.categorize_error(e),
                       "error":type(e).__name__+": "+str(e)[:180]})
    return record

def shard(day,roster,roster_hash,shard_index,download=archive.retrieve,
          workers=MAX_WORKERS,now=None):
    current=now or dt.datetime.now(dt.timezone.utc)
    target=dt.date.fromisoformat(day)
    if target>=current.date()-dt.timedelta(days=1):
        raise ValueError("ARCHIVE_PUBLICATION_BUFFER_REQUIRED")
    if shard_index<0 or workers<1 or workers>MAX_WORKERS:
        raise ValueError("SHARD_OR_WORKER_BOUNDS_INVALID")
    first=shard_index*BATCHES_PER_SHARD*BATCH_SIZE
    selected=roster[first:first+BATCHES_PER_SHARD*BATCH_SIZE]
    if not selected:raise ValueError("SHARD_OUTSIDE_ROSTER")
    previous=(target-dt.timedelta(days=1)).isoformat()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures={executor.submit(scan_symbol,sym,previous,day,download):sym
                 for sym in selected}
        records={futures[f]:f.result() for f in concurrent.futures.as_completed(futures)}
    ordered=[records[s] for s in selected]
    errors=[r for r in ordered if r["status"]=="ERROR"]
    return {"version":VERSION,"source":PROVENANCE,"date_utc":day,
            "previous_date_utc":previous,"catalog_usdt_count":len(roster),
            "roster_sha256":roster_hash,"shard_index":shard_index,
            "shard_start_index":first,"shard_size":len(selected),
            "status":"PASS_WITH_OBSERVED_ARCHIVE_ABSENCES" if not errors
                     else "SOURCE_OR_INTEGRITY_ERRORS",
            "verified_two_day_symbols":sum(r["status"]=="TWO_VERIFIED_CLOSED_DAYS" for r in ordered),
            "observed_archive_absent_symbols":sum(r["status"]=="OFFICIAL_ARCHIVE_DAY_ABSENT" for r in ordered),
            "errors":len(errors),"records":ordered,
            "historical_point_in_time_active_membership_certified":False,
            "original_p2_ranking_trade_eligible":False}

def merge(day,roster,roster_hash,shards):
    """Only merge a complete contiguous manifest of all frozen S3 symbols."""
    from historical_pit_universe_v1 import reconstruct,dayts
    target=dt.date.fromisoformat(day)
    expected=(len(roster)+BATCHES_PER_SHARD*BATCH_SIZE-1)//(
        BATCHES_PER_SHARD*BATCH_SIZE)
    if len(shards)!=expected:raise ValueError("SHARD_COUNT_INCOMPLETE")
    by_symbol={}; all_records=[]
    for index,report in enumerate(sorted(shards,key=lambda x:x["shard_index"])):
        if (report.get("shard_index")!=index or report.get("date_utc")!=day
            or report.get("roster_sha256")!=roster_hash
            or report.get("catalog_usdt_count")!=len(roster)
            or report.get("source")!=PROVENANCE
            or report.get("status")!="PASS_WITH_OBSERVED_ARCHIVE_ABSENCES"
            or len(report["records"])!=report["shard_size"]):
            raise ValueError("SHARD_DATE_ROSTER_OR_STATUS_MISMATCH")
        start=index*BATCHES_PER_SHARD*BATCH_SIZE
        wanted=roster[start:start+BATCHES_PER_SHARD*BATCH_SIZE]
        if [r["symbol"] for r in report["records"]]!=wanted:
            raise ValueError("SHARD_SYMBOL_ORDER_OR_MEMBERSHIP_CHANGED")
        for r in report["records"]:
            if r["symbol"] in by_symbol:raise ValueError("DUPLICATE_SHARD_SYMBOL")
            by_symbol[r["symbol"]]=r
            all_records.append(r)
    if len(by_symbol)!=len(roster) or set(by_symbol)!=set(roster):
        raise ValueError("INCOMPLETE_ARCHIVED_SYMBOL_COVERAGE")
    if any(r["status"]=="ERROR" for r in all_records):
        raise ValueError("SOURCE_ERROR_IN_MERGED_RECORDS")
    verified=[r for r in all_records if r["status"]=="TWO_VERIFIED_CLOSED_DAYS"]
    absent=[r for r in all_records if r["status"]=="OFFICIAL_ARCHIVE_DAY_ABSENT"]
    if "BTCUSDT" not in {r["symbol"] for r in verified}:
        raise ValueError("BTC_CONTROL_TWO_DAYS_NOT_VERIFIED")
    data={}
    for record in verified:
        data[record["symbol"]]={
            record["previous"]["open_time_ms"]:record["previous"]["candle"],
            record["latest"]["open_time_ms"]:record["latest"]["candle"]}
    # Reuse existing ORIGINAL PIT rank and proxy implementation, never
    # duplicate/reinterpret sort, but no 90d leader history is available here.
    snapshot=reconstruct(data,target)
    output={"version":"archived-usdt-pit-merge-v1","status":"HISTORICAL_RANK_OBSERVATIONAL_ONLY",
            "asof_day_utc":day,"source":PROVENANCE,"roster_sha256":roster_hash,
            "historical_archived_symbols_checked":len(roster),
            "two_day_verified_rankable_symbols":len(verified),
            "explicit_archive_missing_symbols":len(absent),
            "unexpected_data_errors":0,
            "ranking_function":"historical_pit_universe_v1.reconstruct",
            "observed_market_top10":snapshot["original_market_top10"],
            "observed_market_top10_symbols":[r["symbol"] for r in snapshot["original_market_top10"]],
            "ranked_count":snapshot["universe_observed_24h"],
            "historical_point_in_time_active_membership_certified":False,
            "leader_90d_gate_history_complete":False,
            "original_P2_full_market_rank_certified":False,
            "eligible_for_live_paper_entries":False,
            "no_retroactive_5min_trades":True,
            "observed_archive_absences_not_proof_of_delisting":True}
    return output

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--day",required=True)
    p.add_argument("--catalog-file",required=True)
    p.add_argument("--shard-index",type=int)
    p.add_argument("--merge-dir")
    p.add_argument("--out-dir",required=True)
    args=p.parse_args()
    out=pathlib.Path(args.out_dir);out.mkdir(parents=True,exist_ok=True)
    try:
        catalog=json.loads(pathlib.Path(args.catalog_file).read_text(encoding="utf8"))
        symbols,digest=catalog_roster(catalog)
        if args.shard_index is not None:
            report=shard(args.day,symbols,digest,args.shard_index)
            name="shard_audit.json"
            passed=report["status"]=="PASS_WITH_OBSERVED_ARCHIVE_ABSENCES"
        elif args.merge_dir is not None:
            files=sorted(pathlib.Path(args.merge_dir).rglob("shard_audit.json"))
            reports=[json.loads(x.read_text(encoding="utf8")) for x in files]
            report=merge(args.day,symbols,digest,reports)
            name="merged_rank_audit.json";passed=True
        else:raise ValueError("NEED_SHARD_INDEX_OR_MERGE_DIR")
    except Exception as exc:
        report={"version":VERSION,"status":"FAIL_CLOSED",
                "error":type(exc).__name__+": "+str(exc)[:220],
                "date_utc":args.day,
                "original_P2_full_market_rank_certified":False,
                "eligible_for_live_paper_entries":False}
        name="merged_rank_audit.json" if args.merge_dir else "shard_audit.json"
        passed=False
    (out/name).write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print("BITLANGLANG_ARCHIVED_USDT_PIT",report["status"],
          report.get("shard_index","merged"),report.get("verified_two_day_symbols",0),
          report.get("error",""))
    raise SystemExit(0 if passed else 3)

if __name__=="__main__":main()
