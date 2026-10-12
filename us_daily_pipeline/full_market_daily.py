#!/usr/bin/env python3
"""Daily raw 1Day SIP bars for every CURRENT eligible US-equity asset.

This captures a prospective market-wide cross-section. Listings are as
observed NOW; it does not reconstruct earlier historical memberships, and
untraded/halted/IPO symbols remain explicit missing records.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys
import urllib.parse
from zoneinfo import ZoneInfo

import broad_universe as u

ROOT=pathlib.Path(__file__).resolve().parent
CHUNK_DEFAULT=50

def raw_market_day(now):
    start,complete,end=u._time_window(now,30)
    return complete,end

def request_group(symbols,key,secret,completed,end,fetcher=u.request_json):
    if not symbols or len(set(symbols))!=len(symbols):
        raise ValueError("FULL_MARKET_GATE_FAILED: duplicate or empty batch")
    if any(not u.SYMBOL_REGEX.fullmatch(x) for x in symbols):
        raise ValueError("FULL_MARKET_GATE_FAILED: invalid symbol")
    # Alpaca Daily bar timestamps are NY midnight represented in UTC;
    # earliest target UTC bar open is at least 00 UTC of that NY date.
    target=completed.isoformat()
    start_utc=dt.datetime.combine(completed,dt.time.min,tzinfo=dt.timezone.utc)
    rows={}
    token=None
    calls=0
    while True:
        params={"symbols":",".join(symbols),"timeframe":"1Day",
                "start":start_utc.isoformat().replace("+00:00","Z"),
                "end":end.astimezone(dt.timezone.utc).isoformat().replace("+00:00","Z"),
                "feed":"sip","adjustment":"raw","limit":"10000"}
        if token:
            params["page_token"]=token
        body=fetcher(u.MARKET_DATA_BASE+"/v2/stocks/bars?"+urllib.parse.urlencode(params),key,secret)
        calls+=1
        if not isinstance(body,dict) or not isinstance(body.get("bars"),dict):
            raise ValueError("FULL_MARKET_GATE_FAILED: malformed bars response")
        for symbol,entries in body["bars"].items():
            if symbol not in symbols:
                raise ValueError("FULL_MARKET_GATE_FAILED: unrequested symbol")
            if not isinstance(entries,list):
                raise ValueError("FULL_MARKET_GATE_FAILED: malformed symbol entries")
            for bar in entries:
                asof=dt.datetime.fromisoformat(bar["t"].replace("Z","+00:00"))
                ny_date=asof.astimezone(ZoneInfo("America/New_York")).date().isoformat()
                if ny_date!=target:
                    # Partial UTC window can include previous day's timestamp;
                    # only the requested completed NY trading session is retained.
                    continue
                o,h,l,c,v=(float(bar[k]) for k in ("o","h","l","c","v"))
                if not (0<l<=min(o,c)<=max(o,c)<=h and v>=0):
                    raise ValueError("FULL_MARKET_GATE_FAILED: invalid OHLCV "+symbol)
                record={"open":o,"high":h,"low":l,"close":c,"volume":v}
                if symbol in rows and rows[symbol]!=record:
                    raise ValueError("FULL_MARKET_GATE_FAILED: duplicate conflicting daily bar")
                rows[symbol]=record
        token=body.get("next_page_token")
        if not token:
            break
        if calls>=100:
            raise RuntimeError("FULL_MARKET_GATE_FAILED: pagination limit")
    return rows,calls

def run(root=ROOT,env=None,fetcher=u.request_json,now=None):
    env=dict(os.environ if env is None else env)
    key=env.get("APCA_API_KEY_ID");secret=env.get("APCA_API_SECRET_KEY")
    if not key or not secret:
        raise RuntimeError("FULL_MARKET_MISSING_SECRETS")
    cap=int(env.get("US_FULL_MARKET_SYMBOL_CAP","0"))
    group_size=int(env.get("US_FULL_MARKET_BATCH_SIZE",str(CHUNK_DEFAULT)))
    if cap<0 or group_size<1 or group_size>100:
        raise ValueError("FULL_MARKET_GATE_FAILED: invalid cap or batch")
    now=now or dt.datetime.now(dt.timezone.utc)
    ny_day,end=raw_market_day(now)
    folder=root/"output"/"universe"
    snapshot=json.loads((folder/"universe_snapshot.json").read_text(encoding="utf-8"))
    assets=json.loads((folder/"current_eligible_assets.json").read_text(encoding="utf-8"))
    if not assets or len(assets)!=snapshot["statistics"]["eligible_current_assets"]:
        raise ValueError("FULL_MARKET_GATE_FAILED: missing eligible asset census")
    observed=dt.datetime.fromisoformat(snapshot["asof_observed_utc"].replace("Z","+00:00"))
    if abs((now-observed).total_seconds())>3600:
        raise ValueError("FULL_MARKET_GATE_FAILED: stale asset snapshot")
    symbols=sorted({x["symbol"] for x in assets})
    if len(symbols)!=len(assets):
        raise ValueError("FULL_MARKET_GATE_FAILED: duplicate tickers in universe")
    expected=len(symbols)
    selected=symbols[:cap] if cap else symbols
    bars={}
    errors=[]
    requests=0
    groups=(len(selected)+group_size-1)//group_size
    for i in range(0,len(selected),group_size):
        batch=selected[i:i+group_size]
        try:
            payload,used=request_group(batch,key,secret,ny_day,end,fetcher=fetcher)
            requests+=used
            bars.update(payload)
        except Exception as exc:
            errors.append({"batch_first":batch[0],"batch_last":batch[-1],
                "batch_size":len(batch),"error":type(exc).__name__+":"+str(exc)[:200]})
        if ((i//group_size)%20==0) or (i+group_size>=len(selected)):
            print("FULL_MARKET_BATCH "+json.dumps({"batch":i//group_size+1,
                "total_groups":groups,"bar_count":len(bars),"errors":len(errors)}),flush=True)
    missing=sorted(set(selected)-set(bars))
    eligible_membership_sha=hashlib.sha256(json.dumps(assets,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    result={"schema_version":"1.0","status":"FAILED_BATCHES" if errors else
            ("NO_SESSION_BARS" if not bars else
             ("CAPPED_PROBE" if cap else "FULL_CURRENT_ASSET_SNAPSHOT_SCANNED")),
        "observed_snapshot_utc":snapshot["asof_observed_utc"],
        "target_market_session":ny_day.isoformat(),
        "run_utc":now.isoformat(),
        "provider":"Alpaca SIP","timeframe":"1Day","adjustment":"raw",
        "membership_kind":"CURRENT_ASSET_SNAPSHOT_AT_RUN_TIME_NOT_HISTORICAL_PIT",
        "historical_survivorship_free":False,
        "eligible_asset_count":expected,"requested_symbols":len(selected),
        "cap_applied":bool(cap),"batch_size":group_size,"batches":groups,
        "api_requests":requests,"observed_daily_bars":len(bars),
        "missing_bars_count":len(missing),"missing_bars_symbols":missing,
        "batch_errors":errors,"membership_digest_sha256":eligible_membership_sha,
        "orders_enabled":False,
        "notes":[
            "Missing bar is recorded, not backfilled with zero or forward price.",
            "All eligible categories include US-equity-class preferred shares and ETFs, not only common stock.",
            "Raw (unadjusted) bars are archived as observed; split/dividend adjustment needed for multi-day returns.",
            "Bar as-of date is a NY completed session, no historical constituent PIT claims."
        ]}
    (folder/"full_market_daily_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    (folder/"full_market_daily_bars.json").write_text(json.dumps({
        "target_market_session":ny_day.isoformat(),
        "membership_digest_sha256":eligible_membership_sha,
        "total_assets":expected,"requested":len(selected),
        "feed":"sip","adjustment":"raw",
        "bars":bars},ensure_ascii=False,separators=(",",":")))
    print("FULL_MARKET_DAILY "+json.dumps({k:result[k] for k in ("status","eligible_asset_count",
        "requested_symbols","observed_daily_bars","missing_bars_count","api_requests","cap_applied")}),flush=True)
    if errors:
        raise RuntimeError("FULL_MARKET_DAILY_BATCH_FAILURES_"+str(len(errors)))
    if not bars:
        # The market may be closed on a US trading holiday; preserve census.
        print("FULL_MARKET_NO_SESSION_BARS; no fabricated market-day data")
    return result

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("FULL_MARKET_DAILY_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
