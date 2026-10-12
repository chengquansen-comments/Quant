#!/usr/bin/env python3
"""Audit durable historical SIP shard coverage.

A set of shards from different AS-OF universes must never be declared a
complete historical PIT universe. Same snapshot digest + uncapped cohorts
+ unique asset IDs are necessary for today's *current* universe, not
sufficient for historical survivorship-free membership.
"""
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import sys

ROOT=pathlib.Path(__file__).resolve().parent

def load(path):
    raw=gzip.decompress(path.read_bytes())
    digest=hashlib.sha256(raw).hexdigest()
    if not path.name.endswith(digest[:16]+".json.gz"):
        raise ValueError("SHARD_COVERAGE_GATE: archive filename sha mismatch")
    record=json.loads(raw)
    if not isinstance(record,dict) or record.get("historic_constituent_PIT_verified") is not False:
        raise ValueError("SHARD_COVERAGE_GATE: unsupported source")
    if record.get("orders_enabled") is not False:
        raise ValueError("SHARD_COVERAGE_GATE: execution enabled")
    return record,digest

def audit(root=ROOT, output=None,now=None,shard_count=64):
    root=root/"history_shards"
    files=sorted(root.glob("shard_*/history_*.json.gz"))
    newest={}
    all_read=0
    errors=[]
    for path in files:
        try:
            record,digest=load(path)
            sid=record["shard_id"]
            count=record["shard_count"]
            if count!=shard_count or not 0<=sid<shard_count:
                raise ValueError("wrong shard identity or shard count")
            expected_prefix="shard_%03d/"%sid
            if not str(path.relative_to(root)).startswith(expected_prefix):
                raise ValueError("shard folder mismatch")
            stamp=dt.datetime.fromisoformat(record["observed_at_utc"].replace("Z","+00:00"))
            old=newest.get(sid)
            if old is None or (stamp,digest)>(old[0],old[1]):
                newest[sid]=(stamp,digest,record,str(path))
            all_read+=1
        except Exception as exc:
            errors.append({"path":str(path),"error":type(exc).__name__+":"+str(exc)[:150]})
    if errors:
        raise ValueError("SHARD_COVERAGE_GATE: corrupt or miscategorized archives: "+str(errors[:3]))
    asset_ids={}
    symbols={}
    mixed_digest=set()
    completed_market_dates=set()
    caps=[]
    complete_shards=[]
    shard_summaries={}
    total_pass=0
    total_selected=0
    for sid,(stamp,sha,r,path) in sorted(newest.items()):
        digest=r["asset_universe_sha256"]
        mixed_digest.add(digest)
        completed_market_dates.add(r.get("collection_trace",{}).get("latest_complete_ny"))
        if r["capped"]:caps.append(sid)
        eligible_shard=r["eligible_in_shard"]
        chosen=len(r["selection"])
        if chosen>eligible_shard:
            raise ValueError("SHARD_COVERAGE_GATE: overfilled selected shard")
        if not r["capped"] and chosen!=eligible_shard:
            raise ValueError("SHARD_COVERAGE_GATE: uncapped shard missing selected records")
        total_selected+=chosen
        pass_count=sum(o["status"]=="PASS" for o in r["outcomes"].values())
        total_pass+=pass_count
        for asset in r["selection"]:
            id=asset["asset_id"]
            symbol=asset["symbol"]
            if id in asset_ids:
                raise ValueError("SHARD_COVERAGE_GATE: asset occurs in different shards")
            if symbol in symbols and symbols[symbol]!=id:
                raise ValueError("SHARD_COVERAGE_GATE: same symbol maps to distinct asset IDs")
            asset_ids[id]=sid
            symbols[symbol]=id
        is_complete=(not r["capped"] and chosen==eligible_shard)
        if is_complete:complete_shards.append(sid)
        shard_summaries[str(sid)]={"archive_path":path,"asof_utc":stamp.isoformat(),
            "sha256":sha,"asset_universe_sha256":digest,
            "eligible_shard":eligible_shard,"selected":chosen,
            "data_passed":pass_count,"history_insufficient_or_stale":chosen-pass_count,
            "uncapped_shard_complete":is_complete,
            "last_completed_market_session":r.get("collection_trace",{}).get("latest_complete_ny")}
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("SHARD_COVERAGE_GATE: now needs time zone")
    dates=[item[0] for item in newest.values()]
    freshest=max(dates).isoformat() if dates else None
    oldest=min(dates).isoformat() if dates else None
    total_universe_sizes={r[2]["eligible_all"] for r in newest.values()}
    aligned=(len(newest)==shard_count and not caps and len(mixed_digest)==1
             and len(total_universe_sizes)==1 and
             total_selected==next(iter(total_universe_sizes),None))
    valid_sessions=sorted(x for x in completed_market_dates if isinstance(x,str) and x)
    same_session=bool(valid_sessions and len(valid_sessions)==1 and len(completed_market_dates)==1)
    session_fresh=False
    if same_session:
        last_date=dt.date.fromisoformat(valid_sessions[0])
        now_utc=now.astimezone(dt.timezone.utc).date()
        session_fresh=0<=(now_utc-last_date).days<=7
    audited={
        "status":"ALIGNED_CURRENT_COHORT_SHARDS" if aligned else "PARTIAL_OR_MUTATING_CURRENT_COHORT",
        "archives_checked":all_read,"shards_expected":shard_count,
        "distinct_shards_present":len(newest),
        "uncapped_shards":len(complete_shards),
        "missing_shards":sorted(set(range(shard_count))-set(newest)),
        "capped_shards":caps,
        "distinct_current_universe_snapshots":len(mixed_digest),
        "current_cohort_coverage_complete":bool(aligned),
        "distinct_last_completed_market_sessions":len(valid_sessions),
        "last_completed_market_sessions":valid_sessions,
        "all_shards_same_completed_session":same_session,
        "current_session_screen_coverage_ready":bool(aligned and same_session and session_fresh),
        "snapshot_cohort_only_never_survivorship_free":True,
        "historical_pit_or_survivorship_free":False,
        "eligible_total_from_shards":sorted(total_universe_sizes),
        "total_unique_selected_asset_ids":len(asset_ids),
        "history_220bar_currently_usable":total_pass,
        "oldest_archive_time_utc":oldest,
        "newest_archive_time_utc":freshest,
        "active_universe_changes_since_first_shard":len(mixed_digest)>1,
        "invalid_or_missing_history_outcomes":total_selected-total_pass,
        "historical_strategies_orders_enabled":False,
        "shards":shard_summaries,
        "limitations":[
          "Completeness requires matching snapshot digest for ALL 64 uncapped shard cohorts.",
          "Even aligned 64 historical price shards are not a historical member/delisting PIT database.",
          "Historical results remain exploratory/in-sample even when candidate screens cover every current asset.",
          "Different acquisition days can produce different current universe membership; do not silently union them.",
          "Different last complete market sessions cannot be presented as one current-date entire-universe signal scan.",
          "Missing history or stale bars cannot be zero-filled or included in technical signals.",
        ]
    }
    output=output or ROOT/"output"/"history_shard"
    output.mkdir(parents=True,exist_ok=True)
    (output/"history_archive_coverage.json").write_text(
        json.dumps(audited,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# 混合资产历史分片覆盖审计","",
        "**全市场目录已覆盖 ≠ 全市场历史220日资料已覆盖 ≠ 无幸存者偏差。**","",
        "- 已归档分片："+str(len(newest))+"/"+str(shard_count),
        "- 无限额已完成分片："+str(len(complete_shards))+"/"+str(shard_count),
        "- 当前目录哈希版本："+str(len(mixed_digest)),
        "- 历史满足220日且最近有行情的资产："+str(total_pass),
        "- 是否一致资产队列全覆盖："+str(aligned),
        "- 是否同一最新完整交易日："+str(same_session),
        "- 是否可称全队列同日策略扫描："+str(audited["current_session_screen_coverage_ready"]),
        "- 历史成分股无偏：否；自动交易：关闭。","",
        "| 分片 | 已选资产 | 研究历史合格 | 观察UTC | 数据哈希一致性待全量 |",
        "|---|---:|---:|---|---|"]
    for sid in sorted(newest):
        row=shard_summaries[str(sid)]
        lines.append("| "+str(sid)+" | "+str(row["selected"])+" | "+
             str(row["data_passed"])+" | "+row["asof_utc"]+" | "+row["asset_universe_sha256"][:12]+" |")
    (output/"history_archive_coverage.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("US_HISTORY_COVERAGE "+json.dumps({k:audited[k] for k in
        ("status","distinct_shards_present","uncapped_shards","distinct_current_universe_snapshots",
         "history_220bar_currently_usable","current_cohort_coverage_complete",
         "current_session_screen_coverage_ready")},ensure_ascii=False),flush=True)
    return audited

if __name__=="__main__":
    try:audit()
    except Exception as exc:
        print("US_HISTORY_COVERAGE_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
