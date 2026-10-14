#!/usr/bin/env python3
"""One verified Alpaca SIP source -> independent SOXS and US-index consumers.

This router does NOT claim a SPY/QQQ index snapshot is the 13,203-asset
mixed-US-equity screen. It preserves SOXS's exact three-symbol audit and
copies the same byte-for-byte QQQ source into US index research. The full
mixed pool is refreshed separately after this one shared-source gate.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import pathlib
import shutil
import sys

ROOT=pathlib.Path(__file__).resolve().parent
SHARED=("SOXS","SOXX","QQQ","SPY")
ROUTES={"soxs":("SOXS","SOXX","QQQ"),"us_market":("SPY","QQQ")}
SCHEMA=("date","open","high","low","close","volume")
VERSION="windows_joint_us_soxs_sip_routes_v1.0"

def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def _validate_rows(path,expected_date):
    rows=[]
    prev=None
    with path.open("r",encoding="utf-8",newline="") as fd:
        reader=csv.DictReader(fd)
        if tuple(reader.fieldnames or ())!=SCHEMA:
            raise ValueError("UNIFIED_SIP_GATE: incompatible source columns")
        for record in reader:
            day=dt.date.fromisoformat(record["date"])
            if prev is not None and day<=prev:
                raise ValueError("UNIFIED_SIP_GATE: duplicate or unordered sessions")
            prev=day
            nums=[float(record[c]) for c in SCHEMA[1:]]
            o,h,l,c,v=nums
            if not all(math.isfinite(x) for x in nums) or not (
                0<l<=min(o,c)<=max(o,c)<=h and v>=0):
                raise ValueError("UNIFIED_SIP_GATE: invalid source OHLCV")
            rows.append((day,nums))
    if not rows or rows[-1][0].isoformat()!=expected_date:
        raise ValueError("UNIFIED_SIP_GATE: missing exact complete market session")
    return rows

def route(source=ROOT/"output"/"shared_sip",output=ROOT/"output"):
    source=pathlib.Path(source)
    output=pathlib.Path(output)
    audit=json.loads((source/"alpaca_audit.json").read_text(encoding="utf-8"))
    if (audit.get("status")!="PASS" or audit.get("provider")!="alpaca"
        or audit.get("feed")!="sip" or audit.get("adjustment")!="split"
        or audit.get("failures") or audit.get("windows",0)<1):
        raise ValueError("UNIFIED_SIP_GATE: missing PASS Alpaca SIP split audit")
    items=audit.get("symbols",[])
    by_symbol={item["symbol"]:item for item in items}
    if len(by_symbol)!=len(items) or set(by_symbol)!=set(SHARED):
        raise ValueError("UNIFIED_SIP_GATE: unexpected shared four-symbol membership")
    days={x["date"] for x in items}
    if len(days)!=1:raise ValueError("UNIFIED_SIP_GATE: mixed close dates")
    session=days.pop()
    if session>audit["latest_complete_ny"]:
        raise ValueError("UNIFIED_SIP_GATE: future or unfinished market session")
    hashes={}
    for symbol in SHARED:
        src=source/(symbol+".csv")
        if not src.is_file():raise ValueError("UNIFIED_SIP_GATE: missing "+symbol+" source CSV")
        rows=_validate_rows(src,session)
        if len(rows)!=by_symbol[symbol]["bars"]:
            raise ValueError("UNIFIED_SIP_GATE: rows disagree with collector audit")
        if abs(rows[-1][1][3]-float(by_symbol[symbol]["close"]))>1e-7:
            raise ValueError("UNIFIED_SIP_GATE: final price disagrees with audit")
        hashes[symbol]=_digest(src)
    raw_sha=_digest(source/"alpaca_audit.json")
    outputs={}
    for group,symbols in ROUTES.items():
        dest=output/group
        dest.mkdir(parents=True,exist_ok=True)
        for symbol in symbols:
            shutil.copyfile(source/(symbol+".csv"),dest/(symbol+".csv"))
            if _digest(dest/(symbol+".csv"))!=hashes[symbol]:
                raise ValueError("UNIFIED_SIP_GATE: route changed source bytes")
        adapted=dict(audit)
        adapted["symbols"]=[by_symbol[s] for s in symbols]
        adapted["shared_source_version"]=VERSION
        adapted["shared_source_symbols"]=list(SHARED)
        adapted["shared_source_audit_sha256"]=raw_sha
        adapted["shared_symbol_sha256"]={s:hashes[s] for s in symbols}
        adapted["source_market_session"]=session
        adapted["orders_enabled"]=False
        (dest/"alpaca_audit.json").write_text(json.dumps(
            adapted,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        outputs[group]={
            "symbols":list(symbols),"market_session":session,
            "csv_sha256":{s:hashes[s] for s in symbols},
            "audit_sha256":_digest(dest/"alpaca_audit.json")}
    # Full-universe Phase4 deliberately has a separate source gate. This is
    # a shared proxy data source, never proof of 64-shard collection.
    report={"status":"PASS_SAME_SIP_SOURCE_ROUTED",
        "version":VERSION,"market_session":session,
        "provider":"alpaca","feed":"sip","adjustment":"split",
        "source_symbol_count":len(SHARED),
        "source_symbols":list(SHARED),
        "source_audit_sha256":raw_sha,"routes":outputs,
        "qqq_reused_identical_bytes":(
            outputs["soxs"]["csv_sha256"]["QQQ"]==
            outputs["us_market"]["csv_sha256"]["QQQ"]),
        "us_13203_asset_collection_complete":False,
        "mixed_cohort_frozen_2026_10_12":True,
        "orders_enabled":False,"alpha_verified":False}
    target=output/"unified_sip_route_audit.json"
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("UNIFIED_SIP_ROUTES "+json.dumps({"status":report["status"],
        "session":session,"shared_qqq":True,"orders_enabled":False}),flush=True)
    return report

if __name__=="__main__":
    try:route()
    except Exception as exc:
        print("UNIFIED_SIP_ROUTE_FAILED "+type(exc).__name__+": "+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
