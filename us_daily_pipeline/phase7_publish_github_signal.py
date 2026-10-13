#!/usr/bin/env python3
"""Publish deduplicated ten-strategy research broadcast to one GitHub Issue/day.

Runs ONLY after the immutable signal broadcast archive is committed to Git.
Issue creation/updates are idempotent on the immutable broadcast SHA, including
retries after a failed GitHub API request. @mention + assignment to repository
owner makes notifications available through GitHub settings; not an order.
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

import history_daily_incremental as incremental

ROOT=pathlib.Path(__file__).resolve().parent
REPO_RE=re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

def gh(path,method="GET",body=None,token=None):
    url="https://api.github.com/"+path
    data=None if body is None else json.dumps(body,ensure_ascii=False).encode("utf-8")
    req=urllib.request.Request(url,data=data,method=method,headers={
        "Authorization":"Bearer "+str(token),
        "Accept":"application/vnd.github+json",
        "X-GitHub-Api-Version":"2022-11-28",
        "User-Agent":"Quant-Research-Broadcast/1.0",
        "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=30) as response:
            payload=response.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except urllib.error.HTTPError as exc:
        raise RuntimeError("BROADCAST_NOTIFY_GATE: GitHub API HTTP "+str(exc.code)) from exc

def find_daily_issue(repo,date,transport,token):
    title="【Quant十策略·研究候选播报】"+date
    found=[]
    for page in range(1,31):
        path="repos/"+repo+"/issues?state=all&per_page=100&page="+str(page)
        results=transport(path,token=token)
        if not isinstance(results,list):
            raise ValueError("BROADCAST_NOTIFY_GATE: malformed GitHub issue listing")
        for entry in results:
            if "pull_request" not in entry and entry.get("title")==title:
                found.append(entry)
        if len(results)<100:break
    if len(found)>1:
        raise ValueError("BROADCAST_NOTIFY_GATE: ambiguous same-day broadcast issues")
    return found[0] if found else None

def find_marker(transport,repo,issue_number,marker,token):
    for page in range(1,31):
        path="repos/"+repo+"/issues/"+str(issue_number)+"/comments?per_page=100&page="+str(page)
        comments=transport(path,token=token)
        if not isinstance(comments,list):
            raise ValueError("BROADCAST_NOTIFY_GATE: malformed comment listing")
        if any(marker in str(c.get("body","")) for c in comments):
            return True
        if len(comments)<100:break
    return False

def publish(root=ROOT,env=None,transport=gh,now=None):
    env=dict(os.environ if env is None else env)
    now=now or dt.datetime.now(dt.timezone.utc)
    details=json.loads((root/"output"/"broadcast"/"broadcast_audit.json").read_text(encoding="utf-8"))
    if details["orders_enabled"] is not False or details.get("alpha_verified") is not False:
        raise ValueError("BROADCAST_NOTIFY_GATE: unsafe execution/alpha claim")
    if details.get("publish_issue") is not True:
        result={"status":"NO_NEW_CURRENT_SESSION_SIGNALS_TO_NOTIFY",
                "market_session":details["market_session"],
                "candidate_set_sha256":details["candidate_set_sha256"],
                "issue_url":None,"orders_enabled":False}
        emit(root,result)
        return result
    path=root/details["archive_path"]
    compressed=path.read_bytes()
    raw=gzip.decompress(compressed)
    sha=hashlib.sha256(raw).hexdigest()
    if (sha!=details["revision_sha256"] or
        not path.name.endswith(sha[:16]+".json.gz")):
        raise ValueError("BROADCAST_NOTIFY_GATE: immutable broadcast artifact SHA changed")
    payload=json.loads(raw)
    session=payload["market_session"]
    if (session!=details["market_session"] or
        payload.get("candidate_set_sha256")!=details["candidate_set_sha256"] or
        payload.get("live_notify_permitted") is not True or
        payload.get("orders_enabled") is not False or
        payload.get("alpha_verified") is not False):
        raise ValueError("BROADCAST_NOTIFY_GATE: unsourced signal notification")
    if session!=incremental.latest_completed_session(now):
        result={"status":"STALE_MARKET_DATE_NOT_PUSHED",
                "market_session":session,"candidate_set_sha256":payload["candidate_set_sha256"],
                "issue_url":None,"orders_enabled":False}
        emit(root,result)
        return result
    full_name=env.get("GITHUB_REPOSITORY","")
    token=env.get("GITHUB_TOKEN")
    if not REPO_RE.fullmatch(full_name) or not token:
        raise RuntimeError("BROADCAST_NOTIFY_GATE: GitHub repository/token unavailable")
    owner=full_name.split("/")[0]
    issue=find_daily_issue(full_name,session,transport,token)
    marker="<!-- quant-research-alert sha256="+sha+" -->"
    link="https://github.com/"+full_name+"/blob/main/us_daily_pipeline/"+details["archive_path"]
    body=("@"+owner+"\n\n"+payload["markdown"]+
          "\n\n不可变研究播报归档："+link+"\n\n"+marker)
    title="【Quant十策略·研究候选播报】"+session
    if issue is None:
        issue=transport("repos/"+full_name+"/issues",method="POST",
                        body={"title":title,"body":body,"assignees":[owner]},
                        token=token)
        status="NEW_DAILY_RESEARCH_ISSUE_PUBLISHED"
    else:
        number=issue["number"]
        if marker in str(issue.get("body","")) or find_marker(
            transport,full_name,number,marker,token):
            status="SAME_RESEARCH_UPDATE_ALREADY_PUBLISHED"
        else:
            transport("repos/"+full_name+"/issues/"+str(number)+"/comments",
                      method="POST",body={"body":body},token=token)
            status="NEW_RESEARCH_DELTA_COMMENT_PUBLISHED"
    result={"status":status,"market_session":session,
            "candidate_set_sha256":payload["candidate_set_sha256"],
            "broadcast_revision_sha256":sha,"issue_number":issue["number"],
            "issue_url":issue["html_url"],
            "new_research_candidates":len(payload["added"]),
            "withdrawn_research_candidates":len(payload["withdrawn"]),
            "total_research_candidates":payload["total_candidates"],
            "orders_enabled":False,"alpha_verified":False}
    emit(root,result)
    return result

def emit(root,result):
    out=root/"output"/"broadcast"
    out.mkdir(parents=True,exist_ok=True)
    (out/"notification_audit.json").write_text(
        json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("US_SIGNAL_NOTIFICATION "+json.dumps(result,ensure_ascii=False),flush=True)

if __name__=="__main__":
    try:publish()
    except Exception as exc:
        print("US_SIGNAL_NOTIFICATION_FAILED "+type(exc).__name__+": "+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
