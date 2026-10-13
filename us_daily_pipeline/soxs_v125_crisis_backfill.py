#!/usr/bin/env python3
"""SOXS v12.5: six FROZEN crisis windows, official ALFRED date-vintage backfill.

Historical, previously inspected stress episodes: not independent OOS. This
module only reads economic data; it never sends orders or promotes strategies.
Data at a signal is isolated by two COMPLETED NYSE sessions. Monthly rules
require exact last NYSE-session observations for two calendar months.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import exchange_calendars as xc
from soxs_v124_weekly_gate import SERIES, STALE, parse_snapshot, date

FROZEN_CRISIS_SHA256 = "352acd3b2d311a58176d243c4d98ecc177fad86553b3d50fc43a4b094476f71a"
CRISES = {
    2018: ("2018-06-06", "2018-12-24"),
    2020: ("2020-02-19", "2020-03-12"),
    2022: ("2022-08-15", "2022-10-14"),
    2024: ("2024-07-10", "2024-08-07"),
    2025: ("2025-01-22", "2025-04-08"),
    2026: ("2026-06-30", "2026-07-29"),
}
RULES = ("VIX_HIGH30", "YIELD_FALL30", "HY_HIGH5", "HY_WIDEN60", "VIX25_HYWIDEN")
RAW_DIR = Path("us_daily_pipeline/output/soxs/fred_v125_raw")
OUTPUT = Path("us_daily_pipeline/output/soxs/fred_v125_crisis_gate.json")
CAL = xc.get_calendar("XNYS")


def nyse_sessions(a, b):
    return [x.date() for x in CAL.sessions_in_range(a.isoformat(), b.isoformat())]


def full_week_end(d):
    return d + dt.timedelta(days=(4-d.weekday()) % 7)


def signal_selection(year):
    """Six complete weeks before, up to six early, and last two crisis weeks.

    Dates come from frozen original v10.8 v87/60% six_crises.csv, not from
    historical market features selected by this research run.
    """
    start, end = map(date, CRISES[year])
    dates = nyse_sessions(start - dt.timedelta(days=70), end)
    grouped = {}
    for d in dates:
        grouped[full_week_end(d)] = d
    first = full_week_end(start)
    earlier = sorted(k for k in grouped if k < first)[-6:]
    within = sorted(k for k in grouped if k >= first and grouped[k] <= end)
    keys = sorted(set(earlier + within[:6] + within[-2:]))
    return [(grouped[k].isoformat(),
             "PRE" if k < first else "EARLY" if k in within[:6] else "TAIL")
            for k in keys]


def vintage_cutoff(signal):
    s = date(signal)
    i = nyse_sessions(s - dt.timedelta(days=15), s)
    if s not in i or len(i) < 3:
        raise ValueError("SIGNAL_NOT_NYSE_SESSION")
    return i[-3].isoformat()


def month_end_session(signal, offset=1):
    if offset not in (1, 2): raise ValueError("BAD_REF_MONTH")
    first = date(signal).replace(day=1)
    for _ in range(offset):
        first = (first - dt.timedelta(days=1)).replace(day=1)
    final = ((first.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
             - dt.timedelta(days=1))
    return nyse_sessions(first, final)[-1].isoformat()


def monthly_point(payload, month_last, vintage, factor):
    if payload.get("realtime_start") != vintage or payload.get("realtime_end") != vintage:
        raise ValueError("WRONG_VINTAGE")
    cutoff = date(vintage)
    wanted = date(month_last)
    if wanted > cutoff:
        return {"status": "MONTH_END_AFTER_ASOF_CUTOFF"}
    for r in payload.get("observations", []):
        d = date(r["date"])
        if d > cutoff or not (date(r["realtime_start"]) <= cutoff <= date(r["realtime_end"])):
            raise ValueError("FUTURE_OR_REVISED_DATA")
        if d != wanted: continue
        if r.get("value") in (None, "."):
            return {"status": "MONTH_END_VALUE_NOT_AVAILABLE"}
        value = float(r["value"])
        import math
        if not math.isfinite(value): raise ValueError("NONFINITE_VALUE")
        if factor == "VIX" and not (0 < value < 300): raise ValueError("BAD_VIX")
        if factor != "VIX" and not (-5 < value < 100): raise ValueError("BAD_RATE")
        return {"status": "MONTH_END_ASOF_VALID", "observation_date": month_last, "value": value}
    return {"status": "MONTH_END_OBSERVATION_MISSING"}


def derive_rules(factors):
    """Pre-existing 5 rule thresholds, no optimization or same-month values."""
    def m(f,period):
        x=factors.get(f,{})
        row=x.get(period,{})
        return row.get("value") if row.get("status")=="MONTH_END_ASOF_VALID" else None
    v, y, h = m("VIX","prior_month"),m("DGS10","prior_month"),m("HY_OAS","prior_month")
    yp, hp = m("DGS10","two_months_prior"),m("HY_OAS","two_months_prior")
    return {
        "VIX_HIGH30": v>=30 if v is not None else None,
        "YIELD_FALL30": y-yp<=-0.30 if y is not None and yp is not None else None,
        "HY_HIGH5": h>=5 if h is not None else None,
        "HY_WIDEN60": h-hp>=0.60 if h is not None and hp is not None else None,
        "VIX25_HYWIDEN": v>=25 and h-hp>=0.30 if v is not None and h is not None and hp is not None else None,
    }


def request_series(factor,vintage,key,attempts=3):
    # 100 calendar days cover both fully preceding months, including holidays.
    begin=(date(vintage)-dt.timedelta(days=100)).isoformat()
    params={"series_id":SERIES[factor], "api_key":key, "file_type":"json",
            "realtime_start":vintage,"realtime_end":vintage,
            "observation_start":begin,"observation_end":vintage}
    url="https://api.stlouisfed.org/fred/series/observations?"+urlencode(params)
    for attempt in range(attempts):
        try:
            with urlopen(Request(url,headers={"User-Agent":"SOXS-v12.5-asof-audit"}),
                         timeout=35) as res:
                raw=res.read(3000001)
            if len(raw)>3000000: raise ValueError("OVERSIZE_RESPONSE")
            obj=json.loads(raw)
            if "error_code" in obj:
                return None,None,{"status":"API_ERROR","code":int(obj["error_code"])}
            return obj,raw,None
        except HTTPError as ex:
            if ex.code in (429,500,502,503,504) and attempt<attempts-1:
                time.sleep(2**attempt+1)
                continue
            return None,None,{"status":"HTTP_ERROR","code":ex.code}
        except (URLError,TimeoutError) as ex:
            if attempt<attempts-1:
                time.sleep(2**attempt+1)
                continue
            return None,None,{"status":"NETWORK_FAILURE","error_type":type(ex).__name__}
        except Exception as ex:
            return None,None,{"status":"FETCH_FAILURE","error_type":type(ex).__name__}
    raise AssertionError("UNREACHABLE")


def audit_one(signal,phase,key,delay):
    vintage = vintage_cutoff(signal)
    prev = month_end_session(signal,1)
    prev2 = month_end_session(signal,2)
    out={"signal_date":signal,"phase":phase,"cutoff_vintage":vintage,
         "prior_month_end":prev,"two_months_prior_end":prev2,"factors":{}}
    for factor in SERIES:
        time.sleep(delay)
        obj,raw,error=request_series(factor,vintage,key)
        if error is not None:
            out["factors"][factor]=error
            continue
        digest=hashlib.sha256(raw).hexdigest()
        path=RAW_DIR/(SERIES[factor]+"__"+vintage+".json")
        if path.exists() and path.read_bytes()!=raw:
            out["factors"][factor]={"status":"RESPONSE_CHANGED_ON_DISK"}
            continue
        if not path.exists(): path.write_bytes(raw)
        try:
            spot=parse_snapshot(obj,factor,vintage)
            if spot["status"]=="VINTAGE_STRUCTURAL_PASS":
                so=date(spot["observation_date"])
                age=sum(s>so for s in nyse_sessions(so, date(signal)))
                spot["age_nyse_sessions"]=age
                if age > STALE[factor]: spot["status"]="STALE_SPOT_ASOF"
            prior=monthly_point(obj,prev,vintage,factor)
            prior2=monthly_point(obj,prev2,vintage,factor)
        except Exception as ex:
            out["factors"][factor]={"status":"VALIDATION_FAILED",
                                    "error_type":type(ex).__name__}
            continue
        out["factors"][factor]={
            "status":"OFFICIAL_RESPONSE_PARSED",
            "series_id":SERIES[factor],
            "response_sha256":digest,
            "raw_file":path.name,
            "spot":spot,"prior_month":prior,"two_months_prior":prior2}
    out["rules"]=derive_rules(out["factors"])
    out["core3_spot"]=all(out["factors"].get(f,{}).get("spot",{}).get("status")=="VINTAGE_STRUCTURAL_PASS"
                          for f in ("VIX","DGS2","DGS10"))
    out["P0_spot"]=out["core3_spot"] and out["factors"].get("HY_OAS",{}).get("spot",{}).get("status")=="VINTAGE_STRUCTURAL_PASS"
    out["monthly_known_rules"]=sum(x is not None for x in out["rules"].values())
    out["monthly_triggered_rules"]=[k for k,v in out["rules"].items() if v is True]
    return out


def run(years,delay):
    key=os.environ.get("FRED_API_KEY","").strip()
    report={
        "schema":"soxs_v125_six_frozen_crises_official_alfred_date_asof_v1",
        "created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
        "source":"FRED_ALFRED_OFFICIAL_HTTP",
        "frozen_crises_sha256":FROZEN_CRISIS_SHA256,
        "years":years, "embargo_completed_nyse_sessions":2,
        "rule_definitions_unchanged":list(RULES),
        "historical_already_researched":True,
        "independent_oos":False,"exact_intraday_release_certified":False,
        "account_L3_simulated":False,"auto_orders":False,
        "promotion":"KEEP_V1_9","by_year":{},"events":[]
    }
    if not key:
        report["status"]="BLOCKED_NO_FRED_API_KEY"
    else:
        RAW_DIR.mkdir(parents=True,exist_ok=True)
        for year in years:
            signals=signal_selection(year)
            for signal,phase in signals:
                report["events"].append(audit_one(signal,phase,key,delay))
            selected=[x for x in report["events"] if x["signal_date"] in {s for s,_ in signals}]
            report["by_year"][str(year)]={
                "scheduled_weeks":len(signals),
                "core3_spot_valid":sum(x["core3_spot"] for x in selected),
                "P0_spot_valid":sum(x["P0_spot"] for x in selected),
                "rule_known":{k:sum(x["rules"][k] is not None for x in selected) for k in RULES},
                "rule_triggered":{k:sum(x["rules"][k] is True for x in selected) for k in RULES},
                "phases":{phase:sum(p==phase for _,p in signals) for phase in ("PRE","EARLY","TAIL")},
            }
            print(json.dumps({"year":year,**report["by_year"][str(year)]}),flush=True)
        total=len(report["events"])
        core=sum(x["core3_spot"] for x in report["events"])
        report["summary"]={"scheduled_weekly_signals":total, "core3_spot_valid":core,
                           "P0_spot_valid":sum(x["P0_spot"] for x in report["events"]),
                           "factor_requests":4*total}
        report["status"]="HISTORICAL_DATE_LEVEL_DIAGNOSTIC" if core else "BLOCKED_NO_COMPLETE_CORE3"
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"status":report["status"],"summary":report.get("summary"),
                      "promote":False,"independent_oos":False}),flush=True)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--years",default="2018,2020,2022,2024,2025,2026")
    p.add_argument("--delay-seconds",type=float,default=0.8)
    args=p.parse_args()
    years=[int(x) for x in args.years.split(",") if x]
    if not years or len(set(years))!=len(years) or any(y not in CRISES for y in years):
        p.error("BAD_FROZEN_YEAR_SELECTION")
    if not 0.5<=args.delay_seconds<=5:
        p.error("RATE_LIMIT_DELAY_OUT_OF_RANGE")
    result=run(years,args.delay_seconds)
    if result["status"].startswith("BLOCKED"): raise SystemExit(2)
