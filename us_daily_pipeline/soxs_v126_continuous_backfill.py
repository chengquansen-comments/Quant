#!/usr/bin/env python3
"""SOXS v12.6 continual weekly official ALFRED date-vintage research data.

All weekly NYSE sessions Feb 2016--July 2026, INCLUDING non-crisis controls.
No optimization, orders, new price ingestion, or strategy promotion.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

import soxs_v125_crisis_backfill as m

BEGIN=dt.date(2016,2,17)
END=dt.date(2026,7,7)
RULES=m.RULES
OUT=Path("us_daily_pipeline/output/soxs/fred_v126_continuous_gate.json")
RAW_DIR=Path("us_daily_pipeline/output/soxs/fred_v126_raw")

def continuous_weekly(year):
    if year not in range(2016,2027): raise ValueError("OUTSIDE_FROZEN_PERIOD")
    # Sample globally contiguous weeks before splitting by calendar year:
    # prevents double-counting Dec 31 and the following January trading week.
    lo=max(dt.date(year,1,1)-dt.timedelta(days=7),BEGIN)
    hi=min(dt.date(year,12,31)+dt.timedelta(days=7),END)
    if lo>hi: return []
    sessions=m.nyse_sessions(lo,hi)
    weeks={}
    for s in sessions:weeks[m.full_week_end(s)]=s
    return [v.isoformat() for week_end,v in sorted(weeks.items())
            if v.year==year and week_end<=END]

def phase_at(date_str):
    d=m.date(date_str)
    for y,(start,finish) in m.CRISES.items():
        if m.date(start)<=d<=m.date(finish):return "IN_FROZEN_CRISIS",y
    for y,(start,finish) in m.CRISES.items():
        earliest=m.nyse_sessions(m.date(start)-dt.timedelta(days=50),m.date(start))
        idx=earliest.index(m.date(start))
        lead=earliest[max(0,idx-20)]
        if lead<=d<m.date(start):return "PRE_CRISIS_20_NYSE_SESSIONS",y
    return "NONCRISIS_CONTROL",None

def audit_one(date_str,key,delay):
    phase,linked=phase_at(date_str)
    previous=m.SERIES
    try:
        # Credit series before 2023 are withheld on present-day public ALFRED.
        # Explicit missing, not synthetic values or "zero spread".
        restricted=m.date(date_str)<dt.date(2023,1,1)
        if restricted:
            m.SERIES={f:code for f,code in previous.items() if f!="HY_OAS"}
        m.RAW_DIR=RAW_DIR
        result=m.audit_one(date_str,phase,key,delay)
    finally:
        m.SERIES=previous
    if restricted:
        result["factors"]["HY_OAS"]={"status":"NOT_QUERIED_RESTRICTED_HISTORICAL_CREDIT","series_id":"BAMLH0A0HYM2"}
        result["rules"]=m.derive_rules(result["factors"])
        result["P0_spot"]=False
        result["monthly_known_rules"]=sum(x is not None for x in result["rules"].values())
        result["monthly_triggered_rules"]=[k for k,v in result["rules"].items() if v is True]
    result["linked_frozen_crisis_year"]=linked
    result["year"]=int(date_str[:4])
    return result

def run(year,delay):
    key=os.environ.get("FRED_API_KEY","").strip()
    signals=continuous_weekly(year)
    if not signals or not key: raise ValueError("MISSING_CREDENTIAL_OR_BAD_YEAR")
    result={"schema":"SOXS_v126_continuous_official_alfred_asof_v1",
            "year":year,"period":[signals[0],signals[-1]],
            "created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "source":"FRED_ALFRED_OFFICIAL_HTTP",
            "frozen_label_first":BEGIN.isoformat(),"frozen_label_last":END.isoformat(),
            "crisis_definition_sha256":m.FROZEN_CRISIS_SHA256,
            "macro_rules":list(RULES),
            "vintage_embargo_nyse_sessions":2,
            "credit_series_before_2023":"NOT_QUERIED_RESTRICTED_HISTORICAL_CREDIT",
            "sampling":"EVERY_LAST_COMPLETE_NYSE_SESSION_OF_WEEK",
            "contains_full_noncrisis_controls":True,
            "prespecified_outcomes": {
                "crisis_forecast":"20 completed NYSE sessions before each frozen crisis onset",
                "forward_soxs_risk":"SOXS maximum next-20-session close return >=25pct",
                "action":"temporary cover 15pct of frozen inventory H20 next open, 21-session cooldown",
                "net_value":"frozen v9.7-FP 25bp_5pct local NAV shadow, not L3 account"
            },
            "independent_oos":False,"intraday_publication_certified":False,
            "promotion":"KEEP_V1_9","orders_enabled":False,"events":[]}
    RAW_DIR.mkdir(parents=True,exist_ok=True)
    for i,signal in enumerate(signals):
        result["events"].append(audit_one(signal,key,delay))
        if i%13==12: print(json.dumps({"progress_year":year,"completed":i+1,"total":len(signals)}),flush=True)
    by_status={}
    for r in result["events"]:
        for factor,v in r["factors"].items():
            name=factor+":"+v["status"]
            by_status[name]=by_status.get(name,0)+1
    result["summary"]={
        "weeks":len(signals),
        "P0_spot_valid":sum(bool(x["P0_spot"]) for x in result["events"]),
        "core3_spot_valid":sum(bool(x["core3_spot"]) for x in result["events"]),
        "noncrisis_control_weeks":sum(x["phase"]=="NONCRISIS_CONTROL" for x in result["events"]),
        "precrisis_weeks":sum(x["phase"]=="PRE_CRISIS_20_NYSE_SESSIONS" for x in result["events"]),
        "incrisis_weeks":sum(x["phase"]=="IN_FROZEN_CRISIS" for x in result["events"]),
        "rule_known":{rule:sum(x["rules"][rule] is not None for x in result["events"]) for rule in RULES},
        "rule_triggered":{rule:sum(x["rules"][rule] is True for x in result["events"]) for rule in RULES},
        "factor_status_counts":by_status
    }
    result["status"]="HISTORICAL_DATE_LEVEL_DIAGNOSTIC" if result["summary"]["core3_spot_valid"] else "BLOCKED_NO_VERIFIED_CORE3"
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"year":year,"status":result["status"],"summary":result["summary"],
                      "promotion":"KEEP_V1_9"},ensure_ascii=False),flush=True)
    if result["status"].startswith("BLOCKED"):raise SystemExit(2)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,required=True)
    p.add_argument("--delay-seconds",type=float,default=0.5)
    args=p.parse_args()
    if args.year not in range(2016,2027):p.error("YEAR_NOT_IN_FROZEN_HISTORICAL_PERIOD")
    if not 0.5<=args.delay_seconds<=5:p.error("UNSAFE_REQUEST_RATE")
    run(args.year,args.delay_seconds)
