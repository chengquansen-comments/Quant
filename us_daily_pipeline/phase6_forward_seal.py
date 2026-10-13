#!/usr/bin/env python3
"""Phase6 *first-publication-only* prospective mixed-asset candidate snapshots.

No event before 2026-10-14, no hindsight rescan, no signal after next NYSE
opening, no edits to previously sealed candidates, no real trades.
The separate pre-existing 18-symbol OOS protocol stays unchanged.
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import sys
from zoneinfo import ZoneInfo

import exchange_calendars as xc

import history_shard_batch as history
import prospective_oos

ROOT=pathlib.Path(__file__).resolve().parent
LOCKED_PROTOCOL_BLOB="0cd6394892b956554d965d610e97d9213bacf939"
LOCKED_PROTOCOL_ID="ten_strategies_mixed_13203_future_only_2026_10_14_v1"
FIRST_SESSION="2026-10-14"
FROZEN_COHORT_BLOB="45efbeb6e22154d66f40ee15960676b28b75ed35"
REQUIRED_HORIZONS=(1,5,10,20)
NY_TZ=ZoneInfo("America/New_York")

def load_lock(root=ROOT,verify_sources=True):
    path=root/"phase6_forward_protocol_v1.json"
    if prospective_oos.blob_sha(path)!=LOCKED_PROTOCOL_BLOB:
        raise ValueError("P6_LOCK_GATE: prospective v1 protocol changed after registration")
    p=json.loads(path.read_text(encoding="utf-8"))
    if (p.get("protocol_id")!=LOCKED_PROTOCOL_ID or
        p.get("first_eligible_signal_session")!=FIRST_SESSION or
        p.get("initial_snapshot_git_blob_sha")!=FROZEN_COHORT_BLOB or
        p.get("initial_frozen_asset_count")!=13203 or
        p.get("initial_shards")!=64 or
        tuple(p.get("horizons_trading_sessions_after_signal",[]))!=REQUIRED_HORIZONS or
        p.get("primary_horizon")!=20 or
        p.get("cost_bps_each_side")!=15 or
        p.get("minimum_prospective_sessions",0)<120 or
        p.get("minimum_matured_nonoverlap_per_strategy",0)<30 or
        p.get("entry_rule")!="NEXT_NYSE_SESSION_OPEN_OR_CENSORED_NO_DELAYED_ENTRY" or
        p.get("baseline")!="SPY_SAME_ENTRY_EXIT_SESSIONS_SAME_DIRECTION_GROSS" or
        p.get("preserve_first_valid_daily_snapshot_only") is not True or
        p.get("forbid_backfilled_or_retrospectively_selected_signals") is not True or
        p.get("trades_enabled") is not False or
        p.get("auto_approve_alpha") is not False):
        raise ValueError("P6_LOCK_GATE: weakened eligibility, alpha, cost or execution policy")
    if p["source_git_blobs"]!=prospective_oos.FROZEN_INPUT_BLOBS:
        raise ValueError("P6_LOCK_GATE: research model source identity mismatch")
    if verify_sources:
        for rel,expected in p["source_git_blobs"].items():
            actual=prospective_oos.blob_sha(root/rel)
            if actual!=expected:
                raise ValueError("P6_LOCK_GATE: research model source edited: "+rel)
        if history.FROZEN_COHORT_GIT_BLOB_SHA!=FROZEN_COHORT_BLOB:
            raise ValueError("P6_LOCK_GATE: frozen observed cohort reference changed")
    return p

def session_windows(signal_day):
    cal=xc.get_calendar("XNYS")
    date=dt.date.fromisoformat(signal_day)
    session=cal.date_to_session(date.isoformat(),direction="none")
    if session.date()!=date:
        raise ValueError("P6_TIME_GATE: signal date not NYSE session")
    next_session=cal.next_session(session)
    close=cal.session_close(session).to_pydatetime()
    available_from=close+dt.timedelta(minutes=20)
    cutoff=dt.datetime.combine(next_session.date(),dt.time(9,20),NY_TZ)
    if not available_from<cutoff:
        raise ValueError("P6_TIME_GATE: invalid exchange session timing")
    return available_from,cutoff,next_session.date().isoformat()

def stable(raw):
    return json.dumps(raw,ensure_ascii=False,sort_keys=True,
                      separators=(",",":"),allow_nan=False).encode("utf-8")

def read_research(root,audit):
    source=root/audit["archive_path"]
    if not source.is_file() or not source.name.endswith(".json.gz"):
        raise ValueError("P6_EVIDENCE_GATE: missing source research snapshot")
    plain=gzip.decompress(source.read_bytes())
    sha=hashlib.sha256(plain).hexdigest()
    if sha!=audit["payload_sha256"] or not source.name.endswith(sha[:16]+".json.gz"):
        raise ValueError("P6_EVIDENCE_GATE: source research SHA256 mismatch")
    entry=json.loads(plain)
    if (entry.get("orders_enabled") is not False or
        entry.get("confirmed_trade_signals") is not False or
        entry.get("retrospective_constituent_PIT") is not False or
        entry.get("independent_forward_oos") is not False):
        raise ValueError("P6_EVIDENCE_GATE: original candidate source falsely executable/OOS")
    if entry["phase5_coverage_digest"]["research_candidate_rows"]!=len(entry["candidate_rows"]):
        raise ValueError("P6_EVIDENCE_GATE: candidate count ungrounded")
    return entry,sha

def make_events(source,protocol):
    day=source["market_session"]
    digest=source["phase5_coverage_digest"]
    audit=source["full_daily_audit"]
    if (digest.get("frozen_eligible_assets")!=13203 or
        digest.get("not_yet_in_historical_shards")+digest.get("history_shard_assets")!=13203 or
        digest.get("locked_model_sha256")!=audit.get("model_engine_sha256") or
        audit.get("probe_only") is not False or
        digest.get("market_session")!=day):
        raise ValueError("P6_EVIDENCE_GATE: source population/date/model inconsistency")
    events=[]
    seen=set()
    for item in source["candidate_rows"]:
        if (item["market_session"]!=day or item.get("direction") not in ("LONG","SHORT") or
            item.get("orders_enabled") is not False or
            item.get("confirmed_trade_signal") is not False or
            item.get("historical_pit_unbiased") is not False or
            item.get("independent_oos") is not False or
            item.get("research_candidate") is not True):
            raise ValueError("P6_EVIDENCE_GATE: unsafe original proxy candidate")
        ident=(item["asset_id"],item["strategy_id"])
        if ident in seen:
            raise ValueError("P6_EVIDENCE_GATE: duplicate same-strategy/security daily candidate")
        seen.add(ident)
        signature="|".join((protocol["protocol_id"],day,item["asset_id"],
                            item["strategy_id"],item["direction"]))
        events.append({
            "event_id":hashlib.sha256(signature.encode()).hexdigest(),
            "signal_session":day,
            "asset_id":item["asset_id"],"symbol":item["symbol"],
            "strategy_id":item["strategy_id"],"direction":item["direction"],
            "research_evidence_at_signal":item["evidence"],
            "missing_required_evidence":item["missing_required_evidence"],
            "entry_status":"AWAIT_NEXT_NYSE_OPEN",
            "not_a_trade":True,"orders_enabled":False})
    if len(events)>100000:raise ValueError("P6_EVIDENCE_GATE: too many candidates per session")
    return sorted(events,key=lambda x:x["event_id"])

def seal(root=ROOT,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        raise ValueError("P6_TIME_GATE: naive observation clock")
    now=now.astimezone(dt.timezone.utc)
    protocol=load_lock(root)
    folder=root/"output"/"forward_oos"
    folder.mkdir(parents=True,exist_ok=True)
    audit=json.loads((root/"output"/"incremental"/"phase5_research_archive_audit.json").read_text(encoding="utf-8"))
    source,sha=read_research(root,audit)
    day=source["market_session"]
    if day!=audit["market_session"]:
        raise ValueError("P6_EVIDENCE_GATE: report session mismatch")
    frozen_assets,_,expected_cohort=history.load_frozen_cohort(root)
    if source["original_frozen_asset_cohort"]!=expected_cohort or len(frozen_assets)!=33571:
        raise ValueError("P6_EVIDENCE_GATE: wrong frozen observed asset census")
    model_sha=hashlib.sha256((root/"supplemental_research.py").read_bytes()).hexdigest()
    if source["frozen_model_engine_sha256"]!=model_sha:
        raise ValueError("P6_EVIDENCE_GATE: candidate model SHA is not frozen model engine")
    events=make_events(source,protocol)
    status="WAIT_FIRST_ELIGIBLE_PROSPECTIVE_SESSION"
    archive=None
    first,cutoff,next_session=session_windows(day)
    sealed_dir=root/"forward_signals"/day[:4]/day[5:7]/day[8:10]
    old=sorted(sealed_dir.glob("signal_*.json.gz"))
    if len(old)>1:
        raise ValueError("P6_LEDGER_GATE: multiple locked event editions for one session")
    if old:
        data=gzip.decompress(old[0].read_bytes())
        existing_sha=hashlib.sha256(data).hexdigest()
        if not old[0].name.endswith(existing_sha[:16]+".json.gz"):
            raise ValueError("P6_LEDGER_GATE: existing locked event archive corrupt")
        registered=json.loads(data)
        if (registered["protocol_id"]!=protocol["protocol_id"] or
            registered["signal_session"]!=day or
            registered["next_entry_session"]!=next_session):
            raise ValueError("P6_LEDGER_GATE: previously registered date/protocol mismatch")
        status="ALREADY_LOCKED_FIRST_VALID_SNAPSHOT"
        archive=str(old[0].relative_to(root))
    elif day>=FIRST_SESSION:
        if now<first:
            status="TOO_EARLY_NOT_EOD"
        elif not now<cutoff:
            status="MISSED_PREOPEN_LOCK_DEADLINE_NO_BACKFILL"
        else:
            packed={"schema_version":"1.0",
                "protocol_id":protocol["protocol_id"],
                "protocol_git_blob_sha":LOCKED_PROTOCOL_BLOB,
                "signal_session":day,
                "captured_at_utc":now.isoformat(),
                "observed_not_before_utc":first.isoformat(),
                "entry_preopen_cutoff_ny":cutoff.isoformat(),
                "next_entry_session":next_session,
                "original_phase5_research_sha256":sha,
                "frozen_universe_sha256":source["original_frozen_asset_cohort"],
                "locked_model_engine_sha256":source["frozen_model_engine_sha256"],
                "research_coverage":source["phase5_coverage_digest"],
                "candidate_events":events,
                "orders_enabled":False,"actual_trade_execution":False,
                "alpha_verified":False,"independent_oos_matured":False,
                "not_historical_survivorship_free":True}
            plain=stable(packed)
            content_sha=hashlib.sha256(plain).hexdigest()
            comp=gzip.compress(plain,mtime=0)
            sealed_dir.mkdir(parents=True,exist_ok=True)
            file=sealed_dir/("signal_"+day+"_"+content_sha[:16]+".json.gz")
            if file.exists():
                if file.read_bytes()!=comp:
                    raise ValueError("P6_LEDGER_GATE: immutable collision")
            else:
                file.write_bytes(comp)
            archive=str(file.relative_to(root))
            status="FIRST_VALID_PROSPECTIVE_SNAPSHOT_LOCKED"
    result={"schema_version":"1.0","status":status,
        "protocol_id":protocol["protocol_id"],
        "signal_session":day,"captured_at_utc":now.isoformat(),
        "first_eligible_session":FIRST_SESSION,
        "actual_first_signal_eligibility_met":status in (
            "FIRST_VALID_PROSPECTIVE_SNAPSHOT_LOCKED","ALREADY_LOCKED_FIRST_VALID_SNAPSHOT"),
        "observed_history_shards":source["phase5_coverage_digest"]["archived_shards"],
        "observed_screened_assets":source["phase5_coverage_digest"]["screened_same_session_assets"],
        "total_research_candidates_seen":len(events),
        "sealed_event_archive":archive,
        "next_entry_session":next_session,
        "prospective_cutoff_ny":cutoff.isoformat(),
        "registered_horizons":[1,5,10,20],
        "matured_future_outcomes":0,
        "outcome_alpha_approved":False,
        "orders_enabled":False,
        "retrospective_results_rebranded_as_oos":False}
    (folder/"phase6_signal_gate_audit.json").write_text(
        json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("PHASE6_FORWARD_SIGNAL_GATE "+json.dumps(result,ensure_ascii=False),flush=True)
    return result

if __name__=="__main__":
    try:seal()
    except Exception as exc:
        print("PHASE6_SIGNAL_GATE_FAILED "+type(exc).__name__+":"+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
