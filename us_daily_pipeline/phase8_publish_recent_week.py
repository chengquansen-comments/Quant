#!/usr/bin/env python3
"""Publish the day's audited five-session retrospective research table once.

Uses the Phase5 immutable research archive (not live estimates or a mocked
test result) and shares the daily signal issue when the candidate set is
unchanged. Historical research is never described as live trade performance.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys

import history_daily_incremental as incremental
import phase6_forward_seal as source_lock
import phase7_publish_github_signal as notify
import recent_week_event_study as week_study

ROOT=pathlib.Path(__file__).resolve().parent


def publish(root=ROOT,env=None,transport=notify.gh,now=None):
    env=dict(os.environ if env is None else env)
    now=now or dt.datetime.now(dt.timezone.utc)
    audit_file=root/"output"/"incremental"/"phase5_research_archive_audit.json"
    evidence=json.loads(audit_file.read_text(encoding="utf-8"))
    archived,archive_sha=source_lock.read_research(root,evidence)
    week=archived.get("recent_week_event_study")
    if week is None:
        raise ValueError("WEEK_PUBLISH_GATE: historical research audit missing")
    day=archived["market_session"]
    if (day!=week.get("market_session") or
        week.get("status")!="PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY" or
        week.get("input_shards")!=64 or
        week.get("orders_enabled") is not False or
        week.get("alpha_verified") is not False or
        week.get("independent_forward_oos") is not False or
        week.get("portfolio_backtest") is not False or
        len(week.get("per_strategy",{}))!=10):
        raise ValueError("WEEK_PUBLISH_GATE: invalid historic per-strategy research")
    if incremental.latest_completed_session(now)!=day:
        result={"status":"STALE_WEEKLY_STUDY_NOT_PUBLISHED","date":day}
        print("US_WEEKLY_STUDY_NOTIFICATION "+json.dumps(result))
        return result
    repository=env.get("GITHUB_REPOSITORY","")
    token=env.get("GITHUB_TOKEN")
    if not notify.REPO_RE.fullmatch(repository) or not token:
        raise ValueError("WEEK_PUBLISH_GATE: authenticated repository required")
    owner=repository.split("/")[0]
    digest=hashlib.sha256(json.dumps(week,sort_keys=True,ensure_ascii=False,
                       separators=(",",":")).encode("utf-8")).hexdigest()
    marker="<!-- quant-weekly-event-study sha256="+digest+" -->"
    url="https://github.com/"+repository+"/blob/main/us_daily_pipeline/"+evidence["archive_path"]
    message=("@"+owner+"\n\n"+
        "### 当日十策略日报补充：最近一周已成熟5日事件成绩\n\n"+
        week_study.render(week)+"\n\n"+
        "研究归档 SHA256："+archive_sha+"\n"+
        "不可变研究归档："+url+"\n\n"+marker)
    existing=notify.find_daily_issue(repository,day,transport,token)
    if existing is None:
        title="【Quant十策略·研究候选播报】"+day
        created=transport("repos/"+repository+"/issues",method="POST",
            body={"title":title,"body":message,"assignees":[owner]},token=token)
        result={"status":"NEW_DAILY_ISSUE_WITH_WEEKLY_STUDY",
                "issue_number":created["number"],"issue_url":created["html_url"],"date":day}
    elif marker in existing.get("body","") or notify.find_marker(
        transport,repository,existing["number"],marker,token):
        result={"status":"SAME_WEEKLY_STUDY_ALREADY_PUBLISHED",
                "issue_number":existing["number"],"issue_url":existing["html_url"],"date":day}
    else:
        transport("repos/"+repository+"/issues/"+str(existing["number"])+"/comments",
                  method="POST",body={"body":message},token=token)
        result={"status":"WEEKLY_STUDY_COMMENT_PUBLISHED",
                "issue_number":existing["number"],"issue_url":existing["html_url"],"date":day}
    result.update({"retrospective_only":True,"orders_enabled":False,
        "alpha_verified":False,"week_sha256":digest})
    print("US_WEEKLY_STUDY_NOTIFICATION "+json.dumps(result,ensure_ascii=False),flush=True)
    return result


if __name__=="__main__":
    try:publish()
    except Exception as exc:
        print("US_WEEKLY_STUDY_NOTIFICATION_FAILED "+type(exc).__name__+": "+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
