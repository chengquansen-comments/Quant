#!/usr/bin/env python3
"""Sequential 1..8 current-cohort historical shards per US EOD run.

Preserves a stable (frozen 2026-10-12) mixed US-equity universe, its observed
asset IDs, split-adjusted historical bars, ten research-only screens and
independently auditable coverage. One Git push per scheduled batch.
"""
import datetime as dt
import json
import os
import pathlib
import shutil
import sys

import history_shard_batch as history
import history_shard_coverage as coverage
import research_screen_shard as screens

ROOT=pathlib.Path(__file__).resolve().parent
COPIED=("history_shard_audit.json","history_shard_summary.md",
        "shard_research_candidates.json","shard_research_exclusions.json",
        "shard_research_report.md","shard_screen_audit.json")

def shard_ids(start,count,total):
    if not (isinstance(total,int) and 1<=total<=2048 and
            isinstance(start,int) and 0<=start<total and
            isinstance(count,int) and 1<=count<=8 and count<=total):
        raise ValueError("HISTORY_BATCH_GATE: invalid shard boundaries")
    return [(start+i)%total for i in range(count)]

def resolve_shards(env):
    total=int(env.get("US_HISTORY_SHARD_COUNT","64"))
    count=int(env.get("US_HISTORY_SHARDS_PER_RUN","4"))
    explicit=env.get("US_HISTORY_SHARD_IDS")
    if explicit is None:
        start=int(env.get("US_HISTORY_SHARD_ID","0"))
        return shard_ids(start,count,total)
    if not 1<=count<=8 or not 1<=total<=2048:
        raise ValueError("HISTORY_BATCH_GATE: invalid explicit shard config")
    if explicit=="":
        # Only the verified planner can assert that nothing is pending.
        if env.get("US_HISTORY_PLANNER_VERIFIED")!="1":
            raise ValueError("HISTORY_BATCH_GATE: empty shard set requires planner evidence")
        return []
    fields=explicit.split(",")
    if len(fields)>count or len(fields)>8:
        raise ValueError("HISTORY_BATCH_GATE: excessive explicit shards")
    if any(not item.isdecimal() for item in fields):
        raise ValueError("HISTORY_BATCH_GATE: nonnumeric explicit shard")
    ids=[int(item) for item in fields]
    if len(set(ids))!=len(ids) or any(not 0<=x<total for x in ids):
        raise ValueError("HISTORY_BATCH_GATE: duplicate or out-of-range shard")
    return ids

def run(root=ROOT,env=None,now=None,assets_fn=None,fetcher=None):
    env=dict(os.environ if env is None else env)
    total=int(env.get("US_HISTORY_SHARD_COUNT","64"))
    items=resolve_shards(env)
    count=len(items)
    start=items[0] if items else None
    now=now or dt.datetime.now(dt.timezone.utc)
    collector_args={}
    if assets_fn is not None:collector_args["assets_fn"]=assets_fn
    if fetcher is not None:collector_args["fetcher"]=fetcher
    out=root/"output"/"history_batch"
    out.mkdir(parents=True,exist_ok=True)
    stats=[]
    if not items:
        # Do not synthesize a fresh research cohort when all 64 shards already
        # exist. Coverage audit is still emitted as a scheduled heartbeat.
        cover=coverage.audit(root=root,output=out,shard_count=total)
        if not cover["current_cohort_coverage_complete"]:
            raise RuntimeError("HISTORY_BATCH_GATE: empty planner but incomplete cohort")
    for index,sid in enumerate(items):
        subenv=dict(env,US_HISTORY_SHARD_ID=str(sid))
        h=history.run(root=root,env=subenv,now=now,**collector_args)
        report=screens.run(root=root)
        if report["shard_id"]!=sid or h["sha256"]!=report["history_archive_sha256"]:
            raise ValueError("HISTORY_BATCH_GATE: shard research mismatch")
        dest=root/"history_shards"/("shard_%03d"%sid)
        dest.mkdir(parents=True,exist_ok=True)
        observed=root/"output"/"history_shard"
        original=observed/h["archive"]
        target=dest/h["archive"]
        if target.exists():
            if target.read_bytes()!=original.read_bytes():
                raise ValueError("HISTORY_BATCH_GATE: immutable archive conflict")
        else:
            shutil.copyfile(original,target)
        rowdir=out/("shard_%03d"%sid)
        rowdir.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(original,rowdir/h["archive"])
        for fname in COPIED:
            shutil.copyfile(observed/fname,rowdir/fname)
        stats.append({"id":sid,"selected":h["selected"],"history_pass":h["history_pass"],
              "research_candidates":report["research_candidates"],"sha256":h["sha256"],
              "archive":str(target.relative_to(root)),"source_cohort_mode":h["cohort_mode"]})
        print("US_HISTORY_BATCH_PROGRESS "+json.dumps({
             "completed":index+1,"total":len(items),"shard_id":sid,
             "valid_history":h["history_pass"],"candidates":report["research_candidates"]}),flush=True)
    cover=coverage.audit(root=root,output=out,shard_count=total)
    summary={"status":"FROZEN_BASES_ALREADY_COMPLETE" if not items else
              ("PASS_PARTIAL_BACKFILL" if len(cover["missing_shards"]) else
              "ALL_SHARDS_PRESENT_SUBJECT_TO_SOURCE_ALIGNMENT"),
       "start_shard_id":start,"shards_per_run":count,"shard_ids":items,
       "shard_count":total,"records":stats,
       "current_run_selected":sum(x["selected"] for x in stats),
       "current_run_history_pass":sum(x["history_pass"] for x in stats),
       "current_run_research_candidates":sum(x["research_candidates"] for x in stats),
       "distinct_shards_archived":cover["distinct_shards_present"],
       "eligible_original_frozen_cohort":13203 if env.get("US_HISTORY_COHORT_MODE")=="frozen_2026_10_12" else None,
       "source_population_historically_unbiased":False,
       "independent_oos":False,"orders_enabled":False,
       "remaining_missing_shards":len(cover["missing_shards"])}
    (out/"history_batch_audit.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# 混合资产全市场650日历史补采｜自动轮换批次","",
      "**所有资产不按种类拆分；十策略结果只是研究候选，绝不自动下单。**","",
      "- 本次运行："+str(count)+"个确定性分片（"+",".join(map(str,items))+"）",
      "- 本次覆盖资产："+str(summary["current_run_selected"]),
      "- 满足220日筛选条件："+str(summary["current_run_history_pass"]),
      "- 十策略命中："+str(summary["current_run_research_candidates"]),
      "- 长期历史分片归档："+str(cover["distinct_shards_present"])+"/"+str(total),
      "- 缺失分片："+str(len(cover["missing_shards"])),
      "- 2026-10-12当前混合资产冻结名单回填：是" if env.get("US_HISTORY_COHORT_MODE")=="frozen_2026_10_12" else
        "- 本次使用实时当前名单，不能与其他日期混同",
      "- 无历史幸存者偏差结论：否；独立样本外结论：否。","",
      "| 分片 | 资产 | 可用历史 | 研究候选 |","|---|---:|---:|---:|"]
    for r in stats:lines.append("| "+str(r["id"])+" | "+str(r["selected"])+" | "+
                               str(r["history_pass"])+" | "+str(r["research_candidates"])+" |")
    (out/"history_batch_report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("US_HISTORY_BATCH "+json.dumps({k:summary[k] for k in
        ("status","shard_ids","current_run_selected","current_run_history_pass",
         "current_run_research_candidates","distinct_shards_archived",
         "remaining_missing_shards","orders_enabled")},ensure_ascii=False),flush=True)
    return summary

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_HISTORY_BATCH_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
