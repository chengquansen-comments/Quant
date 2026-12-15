#!/usr/bin/env python3
"""SOXS existing-strategy monitor: genuine daily/weekly history from Alpaca SIP.

This is observational only, not a replacement implementation of v1.9.
Consumes the existing 3 original CSVs with the existing frozen adapter/anchors.
Creates metrics JSON only: no extra price CSV, provider, orders or strategies.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path

import exchange_calendars as xc
from soxs_forward_bridge import SYMBOLS, load_verified_alpaca

START=dt.date(2025,1,2)
EXPECTED_SCHEMA=("date","open","high","low","close","volume")
ROOT=Path(__file__).resolve().parent
DEFAULT_DIR=ROOT/"output"/"soxs"
CAL=xc.get_calendar("XNYS")

def sessions(first,last):
    return [x.date() for x in CAL.sessions_in_range(first.isoformat(),last.isoformat())]

def weeks_from_dates(valid_sessions,closes):
    """Return complete exchange weeks only, including holiday-shortened weeks."""
    week_rows={}
    for day in valid_sessions:
        monday=day-dt.timedelta(days=day.weekday())
        week_rows.setdefault(monday,{})[day]=closes[day]
    finished=[]
    final=valid_sessions[-1]
    for monday,found in sorted(week_rows.items()):
        week_ending=monday+dt.timedelta(days=4)
        scheduled=sessions(monday,week_ending)
        if scheduled and max(scheduled)<=final:
            if set(found)!=set(scheduled):
                # The first sourced trading week may begin before START.
                # Drop this partial warmup week, never treat it as a 10w/30w close.
                if monday<valid_sessions[0]:
                    continue
                raise ValueError("INCOMPLETE_NYSE_WEEK")
            day=scheduled[-1]
            finished.append((day,found[day]))
    return finished

def metric(values,window):
    return sum(values[-window:])/window if len(values)>=window else None

def compute_metrics(all_sessions,series):
    """Pure calculations with explicit length and dates; no future/unclosed week."""
    if len(all_sessions)<250:
        raise ValueError("INSUFFICIENT_250_DAILY_HISTORY")
    latest=all_sessions[-1]
    output={"source":"Alpaca SIP, adjustment=split",
            "latest_daily_session":latest.isoformat(),
            "daily_session_count":len(all_sessions),
            "weekly":"last fully completed NYSE trading week",
            "metrics":{}}
    missing={}
    for symbol in SYMBOLS:
        bars=series[symbol]
        if set(bars)!=set(all_sessions):
            missing[symbol]=sorted((set(all_sessions)-set(bars)))[:4]
            continue
        closes=[bars[day] for day in all_sessions]
        weekly=weeks_from_dates(all_sessions,bars)
        weekly_closes=[x[1] for x in weekly]
        if len(weekly)<35: raise ValueError("INSUFFICIENT_35_COMPLETE_WEEKS:"+symbol)
        last_week_day,week_close=weekly[-1]
        dclose=closes[-1]
        ma20=metric(closes,20)
        ma200=metric(closes,200)
        ma10=metric(weekly_closes,10)
        ma30=metric(weekly_closes,30)
        output["metrics"][symbol]={
            "daily_close":round(dclose,6),
            "day_return_pct":round((dclose/closes[-2]-1)*100,4),
            "5day_return_pct":round((dclose/closes[-6]-1)*100,4),
            "10day_return_pct":round((dclose/closes[-11]-1)*100,4),
            "20day_sma":round(ma20,6),
            "200day_sma":round(ma200,6),
            "vs_20day_sma_pct":round((dclose/ma20-1)*100,4),
            "vs_200day_sma_pct":round((dclose/ma200-1)*100,4),
            "last_complete_week":last_week_day.isoformat(),
            "last_complete_week_close":round(week_close,6),
            "complete_weeks":len(weekly),
            "10week_sma":round(ma10,6),
            "30week_sma":round(ma30,6),
            "vs_10week_sma_pct":round((week_close/ma10-1)*100,4),
            "vs_30week_sma_pct":round((week_close/ma30-1)*100,4),
            "10week_above_30week":ma10>ma30
        }
        output["metrics"][symbol]["4week_close_return_pct"]=round(
            (weekly_closes[-1]/weekly_closes[-5]-1)*100,4)
    if missing:raise ValueError("MISSING_NYSE_SESSIONS:"+str(missing))
    semis=output["metrics"]["SOXX"]
    nasdaq=output["metrics"]["QQQ"]
    if semis["last_complete_week"]!=nasdaq["last_complete_week"]:
        raise ValueError("WEEKLY_DATE_NOT_ALIGNED")
    output["relative_strength"]={
        "SOXX_minus_QQQ_4week_return_pp":round(
            semis["4week_close_return_pct"]-nasdaq["4week_close_return_pct"],4),
        "SOXX_minus_QQQ_10day_return_pp":round(
            semis["10day_return_pct"]-nasdaq["10day_return_pct"],4)
    }
    output["status"]="PASS"
    output["frozen_v19_signal"]="NOT_COMPUTED_ENGINE_NOT_DEPLOYED"
    output["actual_broker_holdings"]="UNKNOWN_NO_BROKER_CONNECTION"
    output["orders_enabled"]=False
    return output

def observed_short_risk(days, ohlc):
    """R06 v1, fixed shares. Use the last six verified, complete XNYS sessions."""
    window = days[-6:]
    if len(window) != 6 or list(window) != sessions(window[0], window[-1]):
        raise ValueError("INCOMPLETE_SOXS_WINDOW")
    for day in window:
        o, h, low, c = ohlc[day]
        if not all(map(math.isfinite, (o, h, low, c))) or not 0 < low <= min(o,c) <= max(o,c) <= h:
            raise ValueError("INVALID_SOXS_OHLC")
    anchor = ohlc[window[0]][3]
    apr, fee, threshold = 0.05, 0.00036, 0.15
    barrier = anchor * (1 + threshold)
    carry = peak = 0.0
    peak_day = first_high = first_close = at_open = None
    for prior, day in zip(window, window[1:]):
        o, high, _, close = ohlc[day]
        carry += ohlc[prior][3] * (apr * (day - prior).days / 365)
        cover = high * (1 + fee) + carry
        loss = cover / anchor - 1
        if loss > peak:
            peak, peak_day = loss, day.isoformat()
        if first_high is None and cover >= barrier:
            first_high = day.isoformat()
            at_open = o * (1 + fee) + carry >= barrier
        if first_close is None and close * (1 + fee) + carry >= barrier:
            first_close = day.isoformat()
    return {
        "version": "SOXS-R06-v1", "mode": "historical_fixed_shares",
        "anchor_session": window[0].isoformat(), "through_session": window[-1].isoformat(),
        "sessions": 5, "borrow_apr": apr, "borrow_day_count": "ACT/365",
        "cover_cost_ratio": fee, "dividends_included": False, "threshold_ratio": threshold,
        "peak_loss_ratio": peak, "peak_session": peak_day,
        "first_high_hit": first_high, "first_hit_at_open": at_open,
        "first_close_hit": first_close,
        "close_only_missed": first_high is not None and first_close is None,
        "orders_enabled": False,
    }


def inspect_raw(root,verified):
    first=START
    last=dt.date.fromisoformat(verified["last"])
    all_sessions=sessions(first,last)
    if not all_sessions or all_sessions[0]!=first:
        raise ValueError("BACKFILL_START_MISSING_FIRST_NYSE_SESSION")
    series={}
    hashes={}
    soxs_ohlc={}
    for symbol in SYMBOLS:
        filename=root/(symbol+".csv")
        data=filename.read_bytes()
        sha=hashlib.sha256(data).hexdigest()
        if sha!=verified["raw_sha256"][symbol]:
            raise ValueError("RAW_SOURCE_HASH_MISMATCH:"+symbol)
        with io.StringIO(data.decode("utf-8"), newline="") as fd:
            reader=csv.DictReader(fd)
            if tuple(reader.fieldnames or ())!=EXPECTED_SCHEMA:
                raise ValueError("RAW_SCHEMA_CHANGED:"+symbol)
            bars={}
            for row in reader:
                day=dt.date.fromisoformat(row["date"])
                if day in bars:raise ValueError("DUPLICATE_SOURCE_DATE")
                close=float(row["close"])
                if not math.isfinite(close) or close<=0:
                    raise ValueError("BAD_SOURCE_PRICE")
                bars[day]=close
                if symbol=="SOXS" and day in all_sessions[-6:]:
                    soxs_ohlc[day]=(float(row["open"]),float(row["high"]),float(row["low"]),close)
        if min(bars)>first or max(bars)!=last:
            raise ValueError("HISTORICAL_BACKFILL_COVERAGE_MISSING:"+symbol)
        hashes[symbol]=sha
        series[symbol]={d:bars[d] for d in all_sessions if d in bars}
    out=compute_metrics(all_sessions,series)
    out["first_required_session"]=START.isoformat()
    out["source_raw_sha256"]=hashes
    out["source_bridge_snapshot_sha256"]=verified["in_memory_snapshot_sha256"]
    out["source_bridge_status"]=verified["status"]
    out["source_anchor_verified"]=(
        verified["frozen_overlap_verified"] and verified["first_new_anchor_verified"])
    if not out["source_anchor_verified"]:
        raise ValueError("FROZEN_BRIDGE_ANCHOR_FAILED")
    out["metrics"]["SOXS"]["observed_short_risk_5d"]=observed_short_risk(all_sessions,soxs_ohlc)
    return out

def run(root=DEFAULT_DIR):
    root=Path(root)
    _,verified=load_verified_alpaca(root)
    output=inspect_raw(root,verified)
    target=root/"soxs_monitor_indicators.json"
    target.write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":"PASS",
      "last":output["latest_daily_session"],
      "last_week":output["metrics"]["SOXX"]["last_complete_week"],
      "complete_weeks":output["metrics"]["SOXX"]["complete_weeks"],
      "first":output["first_required_session"],
      "strategy_signal":"NOT_COMPUTED_NO_FROZEN_V19_ENGINE",
      "orders_enabled":False},ensure_ascii=False),flush=True)
    return output

if __name__=="__main__":
    run()
