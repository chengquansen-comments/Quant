#!/usr/bin/env python3
"""Batch SIP history for one deterministic mixed-asset cohort shard.

Research-only: current Alpaca assets are NOT a historical point-in-time
constituent universe. The user requested one mixed pool; do NOT separate
stocks/ETFs/crypto-linked US-equity securities into different strategies.
"""
import csv
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import sys
import urllib.parse
from zoneinfo import ZoneInfo

import broad_universe as universe

ROOT=pathlib.Path(__file__).resolve().parent
MAX_API_CALLS=1200
COLUMNS=("date","open","high","low","close","volume")

FROZEN_COHORT_FILE="pit_snapshots/2026/10/12/221902Z_0d0a436a1e849a18.json.gz"
FROZEN_COHORT_GIT_BLOB_SHA="45efbeb6e22154d66f40ee15960676b28b75ed35"

def load_frozen_cohort(root=ROOT):
    """Reference the first actually observed complete 2026-10-12 asset cohort.

    The source remains an Oct 12 observation, not a prior historical member
    file. It stabilizes each of the 64 history shards during backfill.
    """
    path=root/FROZEN_COHORT_FILE
    raw=path.read_bytes()
    git_blob_sha=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if git_blob_sha!=FROZEN_COHORT_GIT_BLOB_SHA:
        raise ValueError("HISTORY_COHORT_GATE: observed reference snapshot modified")
    source=json.loads(gzip.decompress(raw))
    if source.get("observation_market_date_ny")!="2026-10-12":
        raise ValueError("HISTORY_COHORT_GATE: observation date mismatch")
    if source.get("not_historical_pit_before_observation") is not True:
        raise ValueError("HISTORY_COHORT_GATE: snapshot must not claim past PIT membership")
    items=source["asset_records"]
    if not isinstance(items,list) or len(items)!=source.get("source_record_count"):
        raise ValueError("HISTORY_COHORT_GATE: incomplete asset reference")
    assets=[{"id":x["asset_id"],"symbol":x["symbol"],"name":x["name"],
             "status":x["status"],"exchange":x["exchange"],
             "tradable":x["tradable"],"fractionable":x["fractionable"],
             "class":"us_equity"} for x in items]
    return assets,"git-observed:"+FROZEN_COHORT_FILE,source["current_active_eligible_sha256"]

def batches(seq,size):
    if not 1<=size<=100:raise ValueError("HISTORY_GATE: invalid batch size")
    for i in range(0,len(seq),size):
        yield seq[i:i+size]

def completed_ny(now):
    return universe._time_window(now,650)[1]

def historical_group(symbols,key,secret,start,end_utc,completed,fetcher=universe.request_json):
    if not symbols or len(symbols)!=len(set(symbols)):
        raise ValueError("HISTORY_GATE: duplicate or empty symbols")
    if any(not universe.SYMBOL_REGEX.fullmatch(s) for s in symbols):
        raise ValueError("HISTORY_GATE: invalid symbol")
    rows={s:{} for s in symbols}
    # Reuse SAME-run SOXS Windows collector SPY/QQQ bytes only when this
    # research shard requests a fully covered exact NYSE date range.
    # No cache/missing coverage => fetch Alpaca SIP normally.
    cache_dir=os.getenv("US_SHARED_SIP_DIR","")
    cached={}
    if cache_dir:
        from market_shared_sip_cache import audited_cache
        cached=audited_cache(cache_dir,start,end_utc,completed,symbols)
        for symbol,history_rows in cached.items():
            rows[symbol].update(history_rows)
    remaining=[symbol for symbol in symbols if symbol not in cached]
    if not remaining:
        print("US_SHARED_SIP_CACHE_REUSED_ALL "+",".join(sorted(cached)),flush=True)
        return rows,0
    if cached:
        print("US_SHARED_SIP_CACHE_REUSED "+",".join(sorted(cached)),flush=True)
    page_token=None
    requests=0
    while True:
        query={"symbols":",".join(remaining),"timeframe":"1Day",
               "start":start.isoformat().replace("+00:00","Z"),
               "end":end_utc.isoformat().replace("+00:00","Z"),
               "feed":"sip","adjustment":"split","limit":"10000"}
        if page_token:query["page_token"]=page_token
        body=fetcher(universe.MARKET_DATA_BASE+"/v2/stocks/bars?"+urllib.parse.urlencode(query),key,secret)
        requests+=1
        if not isinstance(body,dict) or not isinstance(body.get("bars"),dict):
            raise ValueError("HISTORY_GATE: malformed Alpaca response")
        for symbol,group in body["bars"].items():
            if symbol not in rows:raise ValueError("HISTORY_GATE: unrequested symbol "+symbol)
            if not isinstance(group,list):raise ValueError("HISTORY_GATE: malformed series")
            for b in group:
                t=dt.datetime.fromisoformat(b["t"].replace("Z","+00:00"))
                if t.tzinfo is None:raise ValueError("HISTORY_GATE: naive timestamp")
                date=t.astimezone(ZoneInfo("America/New_York")).date()
                if date>completed:continue
                o,h,l,c,v=(float(b[x]) for x in ("o","h","l","c","v"))
                if not (0<l<=min(o,c)<=max(o,c)<=h and v>=0):
                    raise ValueError("HISTORY_GATE: invalid OHLCV "+symbol)
                value=[date.isoformat(),o,h,l,c,v]
                prev=rows[symbol].get(date.isoformat())
                if prev is not None and prev!=value:
                    raise ValueError("HISTORY_GATE: conflicting duplicate bar "+symbol)
                rows[symbol][date.isoformat()]=value
        page_token=body.get("next_page_token")
        if not page_token:break
        if requests>=100:raise RuntimeError("HISTORY_GATE: excessive pagination")
    return rows,requests

def gather_history(symbols,key,secret,now,lookback=650,group_size=35,fetcher=universe.request_json):
    if not 30<=lookback<=3650:raise ValueError("HISTORY_GATE: lookback not 30..3650")
    if not symbols:raise ValueError("HISTORY_GATE: empty shard")
    if len(symbols)!=len(set(symbols)):raise ValueError("HISTORY_GATE: duplicate cohort")
    now_utc=now.astimezone(dt.timezone.utc)
    local_today=now_utc.astimezone(ZoneInfo("America/New_York")).date()
    earliest=local_today-dt.timedelta(days=lookback)
    completed=completed_ny(now_utc)
    cutoff=now_utc-dt.timedelta(minutes=30)
    merged={s:{} for s in symbols}
    windows=0
    count=0
    groups=list(batches(symbols,group_size))
    cursor=earliest
    while cursor<=cutoff.date():
        stop=min(cursor+dt.timedelta(days=29),cutoff.date())
        start=dt.datetime.combine(cursor,dt.time.min,tzinfo=dt.timezone.utc)
        exclusive_end=min(dt.datetime.combine(stop+dt.timedelta(days=1),dt.time.min,tzinfo=dt.timezone.utc),cutoff)
        for group in groups:
            if count>=MAX_API_CALLS:
                raise RuntimeError("HISTORY_GATE: request budget exceeded")
            data,used=historical_group(group,key,secret,start,exclusive_end,completed,fetcher=fetcher)
            count+=used
            if count>MAX_API_CALLS:raise RuntimeError("HISTORY_GATE: request budget exceeded")
            for symbol,items in data.items():
                for date,bar in items.items():
                    old=merged[symbol].get(date)
                    if old is not None and old!=bar:
                        raise ValueError("HISTORY_GATE: conflicting bar across windows "+symbol)
                    merged[symbol][date]=bar
        windows+=1
        if windows%6==0:
            print("HISTORY_SHARD_WINDOWS "+json.dumps({"windows":windows,
                "api_calls":count,"symbols":len(symbols)}),flush=True)
        cursor=stop+dt.timedelta(days=1)
    return {s:[merged[s][d] for d in sorted(merged[s])] for s in symbols},{
        "requests":count,"calendar_windows":windows,"batch_groups":len(groups),
        "latest_complete_ny":completed.isoformat(),"lookback_days":lookback,
        "adjustment":"split","feed":"sip","timeframe":"1Day"}

def pack(payload):
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return gzip.compress(raw,mtime=0),hashlib.sha256(raw).hexdigest()

def run(root=ROOT,env=None,now=None,assets_fn=universe.fetch_assets,fetcher=universe.request_json):
    env=dict(os.environ if env is None else env)
    key=env.get("APCA_API_KEY_ID");secret=env.get("APCA_API_SECRET_KEY")
    if not key or not secret:raise RuntimeError("HISTORY_MISSING_CREDENTIALS")
    now=now or dt.datetime.now(dt.timezone.utc)
    shards=int(env.get("US_HISTORY_SHARD_COUNT","64"))
    shard=int(env.get("US_HISTORY_SHARD_ID","0"))
    cap=int(env.get("US_HISTORY_SYMBOL_CAP","0"))
    group_size=int(env.get("US_HISTORY_BATCH_SIZE","35"))
    lookback=int(env.get("US_HISTORY_LOOKBACK_DAYS","650"))
    cohort_mode=env.get("US_HISTORY_COHORT_MODE","live_current")
    expected_digest=None
    if cohort_mode=="frozen_2026_10_12":
        all_assets,endpoint,expected_digest=load_frozen_cohort(root)
    elif cohort_mode=="live_current":
        all_assets,endpoint=assets_fn(key,secret)
    else:
        raise ValueError("HISTORY_COHORT_GATE: unsupported cohort mode")
    _,selection,tally,digest=universe.prepare_universe(all_assets,shard,shards,cap)
    if expected_digest is not None and digest!=expected_digest:
        raise ValueError("HISTORY_COHORT_GATE: reconstructed eligible ID digest differs from frozen snapshot")
    if not selection:raise RuntimeError("HISTORY_GATE: selected shard empty")
    symbols=[x["symbol"] for x in selection]
    observations,trace=gather_history(symbols,key,secret,now,lookback,group_size,fetcher=fetcher)
    outcomes={}
    for symbol in symbols:
        rows=observations[symbol]
        latest=dt.date.fromisoformat(rows[-1][0]) if rows else None
        last_age=(dt.date.fromisoformat(trace["latest_complete_ny"])-latest).days if latest else None
        state=("PASS" if len(rows)>=220 and last_age is not None and last_age<=7 else
               "INSUFFICIENT_BARS" if len(rows)<220 else "STALE")
        outcomes[symbol]={"asset_id":next(x["asset_id"] for x in selection if x["symbol"]==symbol),
            "bars":len(rows),"last_bar":rows[-1][0] if rows else None,
            "last_bar_age_days":last_age,"status":state}
    passes=sum(x["status"]=="PASS" for x in outcomes.values())
    selected_count=len(selection)
    payload={"schema_version":"1.0","observed_at_utc":now.astimezone(dt.timezone.utc).isoformat(),
        "asset_universe_sha256":digest,"asset_endpoint":endpoint,
        "cohort_mode":cohort_mode,
        "reference_snapshot_git_blob_sha":FROZEN_COHORT_GIT_BLOB_SHA if expected_digest else None,
        "universe_kind":"CURRENT_ACTIVE_US_EQUITY_MIXED_ASSET_COHORT",
        "historic_constituent_PIT_verified":False,
        "shard_id":shard,"shard_count":shards,"capped":bool(tally["shard_truncated_due_to_cap"]),
        "eligible_all":tally["eligible_current_assets"],
        "eligible_in_shard":tally["eligible_in_shard_before_cap"],
        "selection":selection,"outcomes":outcomes,"collection_trace":trace,
        "split_adjusted_not_dividend_adjusted":True,
        "data":observations,"orders_enabled":False,
        "use_case":"RETROSPECTIVE_EXPLORATORY_SCREEN_ONLY_NOT_OOS"}
    zipped,sha=pack(payload)
    dest=root/"output"/"history_shard"
    dest.mkdir(parents=True,exist_ok=True)
    stamp=now.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive="history_%03d_of_%03d_%s_%s.json.gz"%(shard,shards,stamp,sha[:16])
    file=dest/archive
    if file.exists() and file.read_bytes()!=zipped:raise ValueError("HISTORY_GATE: immutable artifact conflict")
    file.write_bytes(zipped)
    status="HISTORY_SHARD_PASS_PARTIAL" if passes else "HISTORY_SHARD_NO_USABLE_DATA"
    audit={"status":status,"archive":archive,"sha256":sha,"shard_id":shard,
           "shard_count":shards,"all_eligible":tally["eligible_current_assets"],
           "shard_eligible":tally["eligible_in_shard_before_cap"],
           "selected":selected_count,"history_pass":passes,
           "insufficient_or_stale":selected_count-passes,
           "capped":tally["shard_truncated_due_to_cap"],
           "cohort_mode":cohort_mode,
           "api_requests":trace["requests"],"windows":trace["calendar_windows"],
           "latest_complete_ny":trace["latest_complete_ny"],
           "source_revision":"current-assets-not-historical-constituents",
           "future_oos_verified":False,"trading_enabled":False}
    (dest/"history_shard_audit.json").write_text(json.dumps(audit,indent=2,ensure_ascii=False))
    (dest/"history_shard_summary.md").write_text(
        "# 美股十大策略｜混合资产历史补采\n\n"
        "**这只是当前资产池的历史价格回填，不是无幸存者偏差历史股票池或OOS。**\n\n"
        +"\n".join("- "+k+"："+str(v) for k,v in audit.items())+"\n",encoding="utf-8")
    print("US_HISTORY_SHARD "+json.dumps(audit,ensure_ascii=False),flush=True)
    if not passes:raise RuntimeError("HISTORY_GATE: no eligible 220-bar assets in this shard")
    return audit

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_HISTORY_SHARD_FAILED "+type(exc).__name__+": "+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
