#!/usr/bin/env python3
"""Optional audit-verified local Alpaca SIP daily cache for the mixed US pool.

Only reuses SPY/QQQ rows already fetched in same Windows joint collector.
No interpolation, future-session data, alternate feeds, or unaudited symbols.
A partial cache is NOT authoritative: callers must fetch the entire requested
period from Alpaca rather than silently fill missing historical sessions.
"""
import csv
import datetime as dt
import hashlib
import json
import math
import pathlib

from zoneinfo import ZoneInfo
import exchange_calendars as xc

INDEXES=frozenset({"SPY","QQQ"})
COLUMNS=("date","open","high","low","close","volume")
VERSION="windows_joint_us_soxs_sip_routes_v1.0"

def audited_cache(path,start,end,completed,symbols):
    path=pathlib.Path(path)
    symbols=set(symbols).intersection(INDEXES)
    if not symbols:return {}
    auditpath=path/"alpaca_audit.json"
    if not auditpath.is_file():return {}
    audit=json.loads(auditpath.read_text(encoding="utf-8"))
    if (audit.get("status")!="PASS" or audit.get("feed")!="sip"
        or audit.get("adjustment")!="split"
        or audit.get("provider")!="alpaca"
        or audit.get("shared_source_version")!=VERSION
        or audit.get("failures") or audit.get("source_market_session")!=completed.isoformat()
        or audit.get("orders_enabled") is not False):
        raise ValueError("UNIFIED_CACHE_GATE: no verified same-session Alpaca SIP cache")
    listed={x["symbol"]:x for x in audit.get("symbols",[])}
    if len(listed)!=len(audit.get("symbols",[])) or set(listed)!={"SPY","QQQ"}:
        raise ValueError("UNIFIED_CACHE_GATE: index cache membership tampered")
    if start.tzinfo is None or end.tzinfo is None or start>=end:
        raise ValueError("UNIFIED_CACHE_GATE: invalid requested source range")
    # Alpaca US 1Day UTC timestamps fall on the same civil date as their
    # NYSE session, even though start=00:00Z is the prior NY calendar day.
    first=start.astimezone(dt.timezone.utc).date()
    last=min(completed,(end-dt.timedelta(microseconds=1)).astimezone(
        ZoneInfo("America/New_York")).date())
    if first>last:return {}
    calendar=xc.get_calendar("XNYS")
    expected=calendar.sessions_in_range(first.isoformat(),last.isoformat())
    if len(expected)==0:return {}
    dates={d.date().isoformat() for d in expected}
    result={}
    for symbol in sorted(symbols):
        f=path/(symbol+".csv")
        if not f.is_file():return {}
        observed=hashlib.sha256(f.read_bytes()).hexdigest()
        if observed!=audit.get("shared_symbol_sha256",{}).get(symbol):
            raise ValueError("UNIFIED_CACHE_GATE: source CSV SHA changed "+symbol)
        known={}
        with f.open("r",encoding="utf-8",newline="") as fh:
            reader=csv.DictReader(fh)
            if tuple(reader.fieldnames or ())!=COLUMNS:
                raise ValueError("UNIFIED_CACHE_GATE: invalid CSV schema")
            prior=""
            for x in reader:
                date=dt.date.fromisoformat(x["date"]).isoformat()
                if date<=prior:
                    raise ValueError("UNIFIED_CACHE_GATE: duplicate or unordered daily session")
                prior=date
                o,h,l,c,v=(float(x[k]) for k in COLUMNS[1:])
                if not all(math.isfinite(n) for n in (o,h,l,c,v)) or not (
                    0<l<=min(o,c)<=max(o,c)<=h and v>=0):
                    raise ValueError("UNIFIED_CACHE_GATE: invalid source bar "+symbol)
                if date in dates:
                    known[date]=[date,o,h,l,c,v]
        if dates.difference(known):
            # Cache isn't complete for requested historical date range: don't
            # blend short cache with network response, fetch fully instead.
            return {}
        if known[max(dates)][4]!=float(listed[symbol]["close"]):
            raise ValueError("UNIFIED_CACHE_GATE: as-of source close mismatch")
        result[symbol]=known
    return result
