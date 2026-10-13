#!/usr/bin/env python3
"""Source-backed Nasdaq public screener market cap evidence for current DAILY overlay.

Research only. This is a publication-time snapshot, not historical PIT; it is
NEVER admissible to backfill a retrospective strategy signal or OOS score.
Never fake capitalization from price/volume or from Alpaca /v2/assets.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

ROOT=pathlib.Path(__file__).resolve().parent
NASDAQ_URL="https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true"
USD=re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
FUND=re.compile(r"\b(ETF|ETN|EXCHANGE TRADED|FUND|TRUST|WARRANT|RIGHTS?|UNIT[S]?|PREFERRED|DEPOSITARY|NOTE[S]?|BOND[S]?|SPAC)\b",re.I)
COMMON=re.compile(r"\b(COMMON STOCK|COMMON SHARES|CLASS [A-Z] COMMON|ORDINARY SHARES|ORDINARY STOCK)\b",re.I)
SYMBOL=re.compile(r"^[A-Za-z0-9.^_-]{1,30}$")

def parse_cap(value):
    s=str(value).strip().replace("$","").replace(",","")
    if not s or s.upper() in {"N/A","NA","NONE","NULL","--","-"}:return None
    suffix=s[-1:].upper()
    if suffix in {"B","M","T"}:
        s=s[:-1]
        mult={"B":1e9,"M":1e6,"T":1e12}[suffix]
    else:mult=1
    if not USD.fullmatch(s):return None
    cap=float(s)*mult
    return cap if 0<cap<1e15 else None

def classify(name):
    value=str(name or "").strip()
    if not value or FUND.search(value):return None
    return "COMMON_STOCK" if COMMON.search(value) else None

def extract(blob):
    obj=json.loads(blob)
    data=obj.get("data")
    if not isinstance(data,dict):raise ValueError("NASDAQ_SIZE_GATE: invalid response")
    rows=data.get("rows")
    if not isinstance(rows,list):rows=(data.get("table") or {}).get("rows")
    if not isinstance(rows,list) or len(rows)<1000:
        raise ValueError("NASDAQ_SIZE_GATE: partial/missing marketwide response")
    result={}
    duplicate=set()
    for x in rows:
        if not isinstance(x,dict):continue
        symbol=str(x.get("symbol","")).strip().upper().replace("/","-")
        if not SYMBOL.fullmatch(symbol):continue
        if symbol in result:duplicate.add(symbol);continue
        cap=parse_cap(x.get("marketCap"))
        kind=classify(x.get("name"))
        result[symbol]={"cap":cap,"security_type":kind,"nasdaq_name":str(x.get("name",""))[:160]}
    for x in duplicate:result.pop(x,None)
    if len(result)<1000:raise ValueError("NASDAQ_SIZE_GATE: too few distinct securities")
    return result

def run(root=ROOT,now=None,fetch=None):
    from history_daily_incremental import latest_completed_session
    import history_shard_batch as history
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("NASDAQ_SIZE_GATE: timestamp must have zone")
    session=latest_completed_session(now)
    cohort_assets,_,cohort=history.load_frozen_cohort(root)
    if not cohort_assets:raise ValueError("NASDAQ_SIZE_GATE: missing cohort")
    # This is only for a fresh post-close daily publication and will never be
    # stored as a contemporaneous fact of an earlier signal/holding period.
    ny=now.astimezone(ZoneInfo("America/New_York"))
    signal=dt.date.fromisoformat(session)
    if (ny.date()-signal).days>4:
        raise ValueError("NASDAQ_SIZE_GATE: noncurrent market snapshot")
    dest=root/"size_filter_evidence"
    target=dest/(session+".json")
    if target.exists():
        old=json.loads(target.read_text(encoding="utf-8"))
        if old.get("market_session")!=session or old.get("cohort_sha256")!=cohort:
            raise ValueError("NASDAQ_SIZE_GATE: cached snapshot identity mismatch")
        old_utc=dt.datetime.fromisoformat(old["retrieved_at_utc"].replace("Z","+00:00"))
        if old_utc.tzinfo is None:raise ValueError("NASDAQ_SIZE_GATE: invalid cached observation")
        old_ny=old_utc.astimezone(ZoneInfo("America/New_York"))
        if old_ny.date()>signal and old_ny.time()>=dt.time(9,30):
            raise ValueError("NASDAQ_SIZE_GATE: cached snapshot is after next market opening")
        print("NASDAQ_SIZE_ALREADY_SEALED "+json.dumps({"session":session,
              "source_sha256":old["source_sha256"],"retrieved":old["retrieved_at_utc"]}))
        return old
    if ny.date()>signal and ny.time()>=dt.time(9,30):
        raise ValueError("NASDAQ_SIZE_GATE: post-next-open quote must not represent prior EOD")
    if fetch is None:
        def fetch():
            req=urllib.request.Request(NASDAQ_URL,headers={
                "User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                "Accept":"application/json,text/plain,*/*",
                "Origin":"https://www.nasdaq.com",
                "Referer":"https://www.nasdaq.com/market-activity/stocks/screener",
                "Accept-Language":"en-US,en;q=0.9"})
            with urllib.request.urlopen(req,timeout=45) as resp:
                if resp.status!=200:raise ValueError("NASDAQ_SIZE_GATE: wrong response")
                raw=resp.read(12*1024*1024)
                if len(raw)>=12*1024*1024:raise ValueError("NASDAQ_SIZE_GATE: oversized payload")
                return raw
    raw=fetch()
    if not isinstance(raw,bytes):raise ValueError("NASDAQ_SIZE_GATE: response must be bytes")
    parsed=extract(raw)
    current={str(x["symbol"]).upper() for x in cohort_assets}
    matched=current.intersection(parsed)
    if len(matched)<500:
        raise ValueError("NASDAQ_SIZE_GATE: unreasonable cross-source symbol coverage")
    observed=now.astimezone(dt.timezone.utc).isoformat()
    cap_rows={}
    types={}
    statuses={"cap_with_verified_security_type":0,"cap_missing":0,"security_type_unknown":0}
    for symbol in sorted(matched):
        x=parsed[symbol]
        if x["security_type"]=="COMMON_STOCK":types[symbol]={"security_type":"COMMON_STOCK"}
        else:statuses["security_type_unknown"]+=1
        if x["cap"] is not None:
            cap_rows[symbol]={"market_cap_usd":x["cap"],
                "asof_date":session,"observed_at_utc":observed,
                "source":"Nasdaq public screener snapshot (publication time, NOT signal-close PIT)",
                "publication_snapshot_only":True,
                "source_sha256":hashlib.sha256(raw).hexdigest()}
        else:statuses["cap_missing"]+=1
        if x["cap"] is not None and x["security_type"]=="COMMON_STOCK":
            statuses["cap_with_verified_security_type"]+=1
    packet={"schema_version":"1.1","market_session":session,
        "cohort_sha256":cohort,"retrieved_at_utc":observed,
        "source_url":NASDAQ_URL,"source_sha256":hashlib.sha256(raw).hexdigest(),
        "publication_time_snapshot_not_signal_close_pit":True,
        "historical_pit_usable":False,
        "screening_policy":"common stocks only; strict name evidence, others unverified",
        "source_rows":len(parsed),"matched_to_frozen_cohort":len(matched),
        "stats":statuses,"security_types":types,"market_caps":cap_rows}
    dest.mkdir(parents=True,exist_ok=True)
    # First valid EOD observation is immutable within a market session.
    target.write_text(json.dumps(packet,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    print("NASDAQ_SIZE_SNAPSHOT "+json.dumps({"session":session,"matched":len(matched),
        "common_cap":statuses["cap_with_verified_security_type"],
        "source_sha256":packet["source_sha256"]}),flush=True)
    return packet

if __name__=="__main__":
    try:run()
    except Exception as ex:
        print("NASDAQ_SIZE_SNAPSHOT_FAILED "+type(ex).__name__+": "+str(ex),file=sys.stderr,flush=True)
        sys.exit(2)
