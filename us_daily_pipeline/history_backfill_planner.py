#!/usr/bin/env python3
"""Phase5 deterministic coverage-first planner for the frozen mixed US-equity pool.

Prioritize incomplete/missing shards, rather than calendar-index rotation
which can skip a failed shard for weeks. A complete shard is complete only
when exact immutable asset_id -> symbol membership matches the 2026-10-12
observed frozen cohort; 220-bar adequacy is an independent per-asset gate.
No crypto spot, equity type split, backdating, trades, or forged PIT.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys

import history_shard_batch as history
import history_shard_coverage as coverage

ROOT=pathlib.Path(__file__).resolve().parent
SHARDS=64
FROZEN_EXPECTED=13203

def reference_shards(root=ROOT):
    frozen,origin,expected=history.load_frozen_cohort(root)
    assets,unused,stats,actual=history.universe.prepare_universe(frozen,0,1,0)
    if actual!=expected or len(assets)!=FROZEN_EXPECTED:
        raise ValueError("P5_COHORT_GATE: frozen asset digest or size mismatch")
    eligible={i:{} for i in range(SHARDS)}
    for asset in assets:
        sid=int(hashlib.sha256(asset["asset_id"].encode()).hexdigest()[:16],16)%SHARDS
        ident=asset["asset_id"]
        if ident in eligible[sid]:
            raise ValueError("P5_COHORT_GATE: duplicate asset_id")
        eligible[sid][ident]=asset["symbol"]
    if sum(map(len,eligible.values()))!=FROZEN_EXPECTED:
        raise ValueError("P5_COHORT_GATE: missing asset ID")
    return eligible,expected

def plan(root=ROOT, count=8, eligible=None, cohort_sha=None, now=None):
    if not 1<=count<=8:raise ValueError("P5_PLAN_GATE: shard count must be 1..8")
    if eligible is None or cohort_sha is None:
        eligible,cohort_sha=reference_shards(root)
    if set(eligible)!=set(range(SHARDS)):
        raise ValueError("P5_PLAN_GATE: cohort does not have exactly 64 shards")
    if len(cohort_sha)!=64 and cohort_sha!="fixture":
        raise ValueError("P5_PLAN_GATE: invalid cohort digest")
    newest={}
    archive_count=0
    for file in sorted((root/"history_shards").glob("shard_*/history_*.json.gz")):
        obj,digest=coverage.load(file)
        archive_count+=1
        sid=obj.get("shard_id")
        if not isinstance(sid,int) or not 0<=sid<SHARDS:
            raise ValueError("P5_PLAN_GATE: archive shard ID invalid")
        if file.parent.name!="shard_%03d"%sid or obj.get("shard_count")!=SHARDS:
            raise ValueError("P5_PLAN_GATE: archive wrong shard directory/count")
        if obj.get("asset_universe_sha256")!=cohort_sha:
            # Different observed membership is not eligible as frozen history.
            continue
        when=dt.datetime.fromisoformat(obj["observed_at_utc"].replace("Z","+00:00"))
        if when.tzinfo is None:
            raise ValueError("P5_PLAN_GATE: archive observation not timezone-aware")
        prior=newest.get(sid)
        if prior is None or (when,digest)>(prior[0],prior[1]):
            newest[sid]=(when,digest,obj)
    bad=[]
    complete=[]
    details=[]
    for sid in range(SHARDS):
        entry=newest.get(sid)
        expected=eligible[sid]
        if not expected:
            raise ValueError("P5_PLAN_GATE: empty frozen shard")
        if entry is None:
            details.append({"shard_id":sid,"status":"NOT_COLLECTED","expected_assets":len(expected)})
            continue
        obj=entry[2]
        chosen=obj.get("selection",[])
        actual={}
        for a in chosen:
            ident=a["asset_id"]
            if ident in actual:raise ValueError("P5_PLAN_GATE: duplicate archived asset_id")
            actual[ident]=a["symbol"]
        if any(ident not in expected or expected[ident]!=symbol for ident,symbol in actual.items()):
            raise ValueError("P5_PLAN_GATE: archived alien asset or symbol mapping")
        if obj.get("capped") or actual!=expected:
            bad.append(sid)
            details.append({"shard_id":sid,"status":"RECOLLECT_INCOMPLETE",
                "expected_assets":len(expected),"archived_assets":len(actual)})
        else:
            if obj.get("collection_trace",{}).get("adjustment")!="split" or obj.get("collection_trace",{}).get("feed")!="sip":
                raise ValueError("P5_PLAN_GATE: non-SIP or unadjusted archive")
            complete.append(sid)
            passed=sum(x.get("status")=="PASS" for x in obj["outcomes"].values())
            details.append({"shard_id":sid,"status":"BASE_ARCHIVED",
                "expected_assets":len(expected),"history_220_recent_pass":passed,
                "last_completed_market_session":obj["collection_trace"]["latest_complete_ny"]})
    missing=[sid for sid in range(SHARDS) if sid not in complete and sid not in bad]
    pending=sorted(bad)+sorted(missing)
    chosen=pending[:count]
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("P5_PLAN_GATE: now not timezone-aware")
    return {
        "status":"FROZEN_COHORT_ARCHIVED_ALL" if not pending else "FROZEN_COHORT_INCOMPLETE",
        "observed_at_utc":now.astimezone(dt.timezone.utc).isoformat(),
        "cohort_sha256":cohort_sha,"frozen_eligible":FROZEN_EXPECTED,
        "planned_shards":chosen,"planned_count":len(chosen),
        "remaining_before_run":len(pending),"complete_shard_ids":complete,
        "complete_shards":len(complete),"repair_priority_shards":bad,
        "missing_shard_ids":missing,
        "archives_checked":archive_count,
        "daily_full_market_screen_ready":False,
        "historically_survivorship_free":False,
        "independent_prospective_oos":False,
        "orders_enabled":False,
        "details":details
    }

def run(root=ROOT,env=None):
    env=dict(os.environ if env is None else env)
    report=plan(root,count=int(env.get("US_HISTORY_SHARDS_PER_RUN","8")))
    output=root/"output"/"history_batch"
    output.mkdir(parents=True,exist_ok=True)
    (output/"phase5_backfill_plan.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    selected=",".join(str(x) for x in report["planned_shards"])
    if env.get("GITHUB_OUTPUT"):
        with open(env["GITHUB_OUTPUT"],"a",encoding="utf-8") as file:
            file.write("shard_ids="+selected+"\n")
            file.write("remaining="+str(report["remaining_before_run"])+"\n")
            file.write("selected_count="+str(report["planned_count"])+"\n")
    print("US_PHASE5_BACKFILL_PLAN "+json.dumps({k:report[k] for k in
        ("status","complete_shards","remaining_before_run",
         "planned_shards","archives_checked","orders_enabled")}),flush=True)
    return report

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_PHASE5_BACKFILL_PLAN_FAILED "+type(exc).__name__+":"+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
