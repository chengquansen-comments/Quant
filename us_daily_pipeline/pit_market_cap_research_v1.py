#!/usr/bin/env python3
"""Historical point-in-time capitalization evidence adapter; research only.

Source contains vendor-attested, already-issued as-of vintage observations
with verifiable release timestamps, security classification and action mapping.
Do NOT use free SEC XBRL shares * current split-adjusted price, current Nasdaq
screener value, or reconstructed future share count. Without independently
sourced PIT records, report BLOCKED and never invent B/C returns.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import pathlib
import sys
from collections import defaultdict
from zoneinfo import ZoneInfo

import threshold_walkforward_v1 as wf
import daily_report

ROOT=pathlib.Path(__file__).resolve().parent
SCHEMA="pit_daily_market_cap_evidence_v1"
COVERAGE_GATE=.99
BASELINE={"id":"P5_ADV10M","price_min":5.0,"adv20_min":10_000_000}
LEVELS={"B_1B":1_000_000_000,"C_2B":2_000_000_000}
COLUMNS=("asset_id","symbol","signal_date","asof_market_date",
         "security_type","market_cap_usd","known_at_utc",
         "vendor_vintage_id","identity_history_verified","corporate_actions_verified")

def _iso(x):
    if not isinstance(x,str):raise ValueError("PIT_CAP_GATE: timestamp missing")
    y=dt.datetime.fromisoformat(x.replace("Z","+00:00"))
    if y.tzinfo is None:raise ValueError("PIT_CAP_GATE: naive timestamp")
    return y.astimezone(dt.timezone.utc)

def _valid_record(e):
    if not all(k in e for k in COLUMNS):
        raise ValueError("PIT_CAP_GATE: missing required daily vintage fields")
    if not isinstance(e["asset_id"],str) or not e["asset_id"]:
        raise ValueError("PIT_CAP_GATE: invalid asset identity")
    if not isinstance(e["symbol"],str) or not e["symbol"]:
        raise ValueError("PIT_CAP_GATE: invalid historical ticker mapping")
    if not isinstance(e["vendor_vintage_id"],str) or not e["vendor_vintage_id"]:
        raise ValueError("PIT_CAP_GATE: missing original observed vendor vintage id")
    if (e["identity_history_verified"] is not True or
        e["corporate_actions_verified"] is not True):
        raise ValueError("PIT_CAP_GATE: missing security mapping or action audit")
    if e["signal_date"]!=e["asof_market_date"]:
        raise ValueError("PIT_CAP_GATE: not a daily market-cap as-of observation")
    dt.date.fromisoformat(e["signal_date"])
    kind=e["security_type"]
    if kind not in ("COMMON_STOCK","NON_COMMON"):
        raise ValueError("PIT_CAP_GATE: missing security type")
    cap=e["market_cap_usd"]
    if kind=="COMMON_STOCK" and (
        not isinstance(cap,(int,float)) or isinstance(cap,bool) or
        not math.isfinite(cap) or cap<=0):
        raise ValueError("PIT_CAP_GATE: invalid PIT market cap")
    if kind=="NON_COMMON" and cap is not None:
        # Fund NAV or market value must not be silently used as equity cap.
        raise ValueError("PIT_CAP_GATE: ETF/noncommon has fake ordinary market cap")
    _iso(e["known_at_utc"])
    return True

def _verified_for_event(e,event):
    if (e["asset_id"]!=event["asset_id"] or e["symbol"]!=event["symbol"] or
        e["signal_date"]!=event["signal"]):
        raise ValueError("PIT_CAP_GATE: identity/date mismatch")
    _valid_record(e)
    event_entry=dt.date.fromisoformat(event["entry"])
    known=_iso(e["known_at_utc"])
    open_utc=dt.datetime.combine(event_entry,dt.time(9,30),
        ZoneInfo("America/New_York")).astimezone(dt.timezone.utc)
    # Published source must have existed before hypothetical next open;
    # a retroactively revised 2026 snapshot cannot be used for 2025 events.
    if known>=open_utc:
        raise ValueError("PIT_CAP_GATE: future published capitalization entered lookahead")
    signal=dt.date.fromisoformat(event["signal"])
    if event_entry<=signal:
        raise ValueError("PIT_CAP_GATE: event entry not after signal")
    return True

def _read_partition_events(folder):
    paths=sorted(folder.glob("events_*.json.gz"))
    if len(paths)!=16:
        raise ValueError("PIT_CAP_GATE: require all 16 frozen study partitions")
    events=[]
    parts=set()
    cohorts=set()
    hashes={}
    for path in paths:
        data=json.loads(gzip.decompress(path.read_bytes()))
        part=data.get("partition")
        if (data.get("partitions")!=16 or not isinstance(part,int) or
            not 0<=part<16 or part in parts):
            raise ValueError("PIT_CAP_GATE: wrong event partition")
        parts.add(part)
        cohorts.add((data.get("session"),data.get("cohort_sha256"),
                     data.get("source_strategy_sha256")))
        events.extend(data["events"])
        hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
    if len(cohorts)!=1 or parts!=set(range(16)):
        raise ValueError("PIT_CAP_GATE: mismatched retrospective events")
    return events,hashes,next(iter(cohorts))

def evaluate(manifest,events,study,expected_hashes):
    source=manifest.get("source",{})
    if (manifest.get("schema_version")!=SCHEMA or
        manifest.get("market_session")!=study["market_session"] or
        manifest.get("cohort_sha256")!=study["cohort_sha256"] or
        source.get("source_type")!="VENDOR_AS_PUBLISHED_DAILY_MARKET_CAP" or
        source.get("historical_point_in_time_vintages_attested") is not True or
        source.get("corporate_actions_data_licensed_and_verified") is not True or
        source.get("security_identity_mapping_verified") is not True or
        not isinstance(source.get("dataset_id"),str) or not source["dataset_id"]):
        raise ValueError("PIT_CAP_GATE: unverified authoritative historical data source")
    if study["source_partition_sha256"]!=expected_hashes:
        raise ValueError("PIT_CAP_GATE: research partitions not cryptographically matched")
    records=manifest.get("records")
    if not isinstance(records,list) or not records:
        raise ValueError("PIT_CAP_GATE: blank historical market-cap source")
    by_key={}
    for row in records:
        _valid_record(row)
        k=(row["asset_id"],row["signal_date"])
        if k in by_key:
            raise ValueError("PIT_CAP_GATE: conflicting/repeated vintage identity")
        by_key[k]=row
    matched=0
    eligible=[]
    unknown=[]
    for ev in events:
        row=by_key.get((ev["asset_id"],ev["signal"]))
        if row is None:
            unknown.append((ev["asset_id"],ev["signal"]))
            continue
        _verified_for_event(row,ev)
        matched+=1
        if row["security_type"]=="COMMON_STOCK":
            eligible.append((ev,row["market_cap_usd"]))
    coverage=matched/len(events) if events else 0
    meta={"market_session":study["market_session"],
          "schema_version":SCHEMA,"source_dataset":source["dataset_id"],
          "source_record_count":len(records),"raw_events":len(events),
          "matched_events":matched,"missing_events":len(unknown),
          "coverage":round(coverage,8),"max_missing_fraction":round(1-COVERAGE_GATE,5),
          "orders_enabled":False,"independent_future_oos":False,
          "fixed_surviving_2026_cohort":True,
          "historical_non_survivors_included":False,
          "alpha_verified":False}
    if coverage<COVERAGE_GATE:
        return {**meta,"status":"BLOCKED_HISTORICAL_PIT_CAP_EVENT_COVERAGE",
                "per_strategy":{},"candidate_parameter_promotions":0}
    registry_ids=list(study["strategies"])
    scores={}
    for sid in registry_ids:
        scores[sid]={}
        for group,minimum in LEVELS.items():
            passed=[ev for ev,cap in eligible if ev["strategy_id"]==sid and cap>=minimum]
            scores[sid][group]={}
            for name,weeks in (
                 ("train",wf.TRAINING_WEEKS),
                 ("validation",wf.VALIDATION_WEEKS),
                 ("holdout",wf.HOLDOUT_WEEKS)):
                picked=wf.gate_events(passed,sid,weeks,BASELINE)
                scores[sid][group][name]=wf.describe(picked,weeks)
    return {**meta,"status":"PASS_CONDITIONAL_FROZEN_COHORT_PIT_B_C_RESEARCH",
            "capitalization_cutoffs_usd":LEVELS,
            "historical_vendor_attestation_required":True,
            "per_strategy":scores,
            "candidate_parameter_promotions":0}

def run(root=ROOT):
    folder=root/"output"/"threshold_study"
    path=folder/"threshold_walkforward.json"
    study=json.loads(path.read_text())
    if study["status"]!="PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH":
        raise ValueError("PIT_CAP_GATE: study must first be completed")
    file=root/"market_cap_pit_evidence"/(study["market_session"]+".json")
    if not file.exists():
        result={"status":"BLOCKED_NO_HISTORICAL_PIT_CAP_SOURCE",
                "market_session":study["market_session"],
                "source_file":str(file.relative_to(root)),
                "explanation":"Need licensed/vendor-attested daily as-published market cap by asset_id and signal date; current Nasdaq screener and SEC filing alone cannot reconstruct split-consistent historical market cap",
                "historical_pit_proven":False,
                "strategies_research_only":10,
                "candidate_parameter_promotions":0,
                "orders_enabled":False,"alpha_verified":False}
    else:
        events,hashes,identity=_read_partition_events(folder)
        if identity[0]!=study["market_session"] or identity[1]!=study["cohort_sha256"]:
            raise ValueError("PIT_CAP_GATE: source asset universe mismatch")
        result=evaluate(json.loads(file.read_text()),events,study,hashes)
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"historical_cap_pit_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print("US_MARKET_CAP_PIT_RESEARCH "+json.dumps({
        "status":result["status"],"orders_enabled":False,
        "promotions":result["candidate_parameter_promotions"]}),flush=True)
    return result

if __name__=="__main__":
    run()
