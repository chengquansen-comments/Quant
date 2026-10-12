#!/usr/bin/env python3
"""Write content-addressed, timestamped daily Alpaca asset observations to Git.

Not historical exchange membership before observation. No secrets are stored.
GitHub workflow commits snapshots to preserve beyond 90-day artifact expiry.
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import sys
from zoneinfo import ZoneInfo

ROOT=pathlib.Path(__file__).resolve().parent.parent

def archive(root=ROOT):
    out=root/"us_daily_pipeline"/"output"/"universe"
    census=json.loads((out/"universe_snapshot.json").read_text(encoding="utf-8"))
    assets=json.loads((out/"full_observed_assets.json").read_text(encoding="utf-8"))
    observed=dt.datetime.fromisoformat(census["asof_observed_utc"].replace("Z","+00:00"))
    if observed.tzinfo is None:
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: snapshot time has no offset")
    if census["universe_kind"]!="CURRENT_ACTIVE_ASSETS_SNAPSHOT_NOT_HISTORICAL_PIT":
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: source marked as historical PIT")
    stats=census["statistics"]
    if len(assets)!=stats["input_asset_records"]:
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: asset list is incomplete")
    if len({x["asset_id"] for x in assets})!=len(assets):
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: duplicate asset IDs")
    if any(not x.get("asset_id") or not x.get("status") for x in assets):
        raise ValueError("PIT_ARCHIVE_GATE_FAILED: blank status or ID")
    asof_ny=observed.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    daily_audit_file=out/"full_market_daily_audit.json"
    observed_eod=None
    if daily_audit_file.exists():
        daily_audit=json.loads(daily_audit_file.read_text(encoding="utf-8"))
        if daily_audit.get("observed_snapshot_utc")!=census["asof_observed_utc"]:
            raise ValueError("PIT_ARCHIVE_GATE_FAILED: daily bars from different member snapshot")
        if daily_audit.get("batch_errors"):
            # Archive the COMPLETE census even if the optional daily bar scan
            # failed; preserve batch errors as explicit audit, no partial bars.
            observed_eod=None
        else:
            daily_bars_path=out/"full_market_daily_bars.json"
            if not daily_bars_path.is_file():
                raise ValueError("PIT_ARCHIVE_GATE_FAILED: missing daily bars payload")
            observed_eod=json.loads(daily_bars_path.read_text(encoding="utf-8"))
            if observed_eod.get("target_market_session")!=daily_audit.get("target_market_session"):
                raise ValueError("PIT_ARCHIVE_GATE_FAILED: session date mismatch")
            if len(observed_eod.get("bars",{}))!=daily_audit.get("observed_daily_bars"):
                raise ValueError("PIT_ARCHIVE_GATE_FAILED: bar count mismatch")
            if daily_audit.get("adjustment")!="raw" or daily_audit.get("provider")!="Alpaca SIP":
                raise ValueError("PIT_ARCHIVE_GATE_FAILED: must capture raw SIP bars only")
    source_payload={
        "schema_version":"1.0","observation_time_utc":observed.astimezone(dt.timezone.utc).isoformat(),
        "observation_market_date_ny":asof_ny,
        "source":"Alpaca /v2/assets asset_class=us_equity",
        "not_historical_pit_before_observation":True,
        "not_survivorship_free_retrospective":True,
        "current_active_eligible_sha256":census["eligible_sha256"],
        "source_record_count":len(assets),
        "active_record_count":stats["active_records"],
        "inactive_record_count":stats["inactive_records"],
        "status_effective_dates_available":False,
        "observation_granularity":"daily_snapshot_only",
        "asset_records":assets,
        "market_daily_audit":daily_audit if daily_audit_file.exists() else None,
        "raw_market_daily_bars":observed_eod if observed_eod is not None else None,
    }
    raw=json.dumps(source_payload,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    digest=hashlib.sha256(raw).hexdigest()
    stamp=observed.astimezone(dt.timezone.utc).strftime("%H%M%SZ")
    dest=(root/"us_daily_pipeline"/"pit_snapshots"/asof_ny[:4]/
          asof_ny[5:7]/asof_ny[8:10]/(stamp+"_"+digest[:16]+".json.gz"))
    compressed=gzip.compress(raw,compresslevel=9,mtime=0)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if dest.read_bytes()!=compressed:
            raise ValueError("PIT_ARCHIVE_GATE_FAILED: immutable snapshot file collision")
    else:
        dest.write_bytes(compressed)
    record={
        "status":"IMMUTABLE_OBSERVATION_ARCHIVED",
        "archive_relative_path":str(dest.relative_to(root)).replace("\\","/"),
        "compressed_bytes":len(compressed),
        "payload_sha256":digest,
        "captured_market_date":asof_ny,
        "membership_retrospective_pit":False,
        "observed_asset_count":len(assets),
        "market_daily_bar_count":len(observed_eod["bars"]) if observed_eod is not None else None,
        "full_daily_coverage":bool(observed_eod is not None and not daily_audit["cap_applied"]),
        "orders_enabled":False}
    (out/"pit_archive_audit.json").write_text(json.dumps(record,ensure_ascii=False,indent=2))
    print("US_PIT_ARCHIVE "+json.dumps(record,ensure_ascii=False),flush=True)
    return record

if __name__=="__main__":
    try:archive()
    except Exception as exc:
        print("US_PIT_ARCHIVE_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
