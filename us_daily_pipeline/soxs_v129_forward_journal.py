#!/usr/bin/env python3
"""SOXS v12.9 append-only, real future as-of evidence (research, never orders).

Consumes the already collected Alpaca SIP artifact. It never calls Alpaca,
does not re-collect stock data, and never models a missing v1.9 account engine.
Only the separate GitHub research journal branch is writable.
"""
import argparse
import base64
import csv
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import build_opener, HTTPRedirectHandler, Request, urlopen
from zoneinfo import ZoneInfo
import zipfile

import exchange_calendars as xc
from soxs_forward_bridge import load_verified_alpaca

REPO = "chengquansen-comments/Quant"
FREEZE = dt.date(2026, 10, 12)
JOURNAL_BRANCH = "research/soxs-v129-journal"
SOURCE_WORKFLOW = "us-daily-market.yml"
SERIES = ("VIXCLS", "DGS2", "DGS10", "BAMLH0A0HYM2",
          "NFCI", "ANFCI", "NFCICREDIT")
NY = ZoneInfo("America/New_York")
OUT = Path("us_daily_pipeline/output/soxs/v129/prospective_status.json")
CAL = xc.get_calendar("XNYS")

def canon(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def digest(x):
    return hashlib.sha256(x).hexdigest()

def sessions(a, b):
    return [v.date() for v in CAL.sessions_in_range(a.isoformat(), b.isoformat())]

def last_completed(now_ny):
    today = now_ny.date()
    ss = sessions(today - dt.timedelta(days=20), today)
    if not ss: raise ValueError("CALENDAR_NO_SESSIONS")
    if ss[-1] == today and now_ny.time() < dt.time(17):
        return ss[-2]
    return ss[-1]

def vintage_for(signal):
    ss = sessions(signal - dt.timedelta(days=20), signal)
    if ss[-1] != signal or len(ss) < 3: raise ValueError("BAD_SIGNAL_DATE")
    return ss[-3]

def gh(url, token, data=None, method=None):
    if not token: raise ValueError("MISSING_GITHUB_TOKEN")
    headers = {"Authorization":"Bearer " + token,
               "Accept":"application/vnd.github+json",
               "X-GitHub-Api-Version":"2022-11-28",
               "User-Agent":"SOXS-v12.9-readonly-research"}
    if data is not None: headers["Content-Type"]="application/json"
    req=Request(url, data=data, headers=headers, method=method)
    with urlopen(req, timeout=45) as response:
        return response.read()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None

def get_artifact_zip(artifact_id, token):
    url=f"https://api.github.com/repos/{REPO}/actions/artifacts/{artifact_id}/zip"
    headers={"Authorization":"Bearer "+token,
             "Accept":"application/vnd.github+json",
             "X-GitHub-Api-Version":"2022-11-28"}
    try:
        build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=35)
        raise ValueError("EXPECTED_GITHUB_SIGNED_REDIRECT")
    except HTTPError as err:
        if err.code not in (301,302,303,307,308):
            raise ValueError("ARTIFACT_REDIRECT_HTTP_" + str(err.code)) from None
        location=err.headers.get("Location")
    if not location or urlparse(location).scheme!="https":
        raise ValueError("INVALID_SIGNED_ARTIFACT_URL")
    # Never forward GITHUB_TOKEN to the signed download host.
    with urlopen(Request(location,headers={"User-Agent":"SOXS-v12.9"}),timeout=60) as fd:
        body=fd.read(50_000_001)
    if len(body)>50_000_000: raise ValueError("SOURCE_ZIP_SIZE_LIMIT")
    return body

def latest_source(token):
    runs=json.loads(gh(f"https://api.github.com/repos/{REPO}/actions/workflows/"
                       f"{SOURCE_WORKFLOW}/runs?branch=main&status=success&per_page=8",
                       token))
    for run in runs.get("workflow_runs", []):
        if (run.get("head_branch")!="main" or run.get("conclusion")!="success"
                or run.get("status")!="completed"): continue
        arts=json.loads(gh(f"https://api.github.com/repos/{REPO}/actions/runs/"
                           f"{run['id']}/artifacts?per_page=50",token))
        matches=[a for a in arts.get("artifacts",[]) if
                 a.get("name")=="us-market-evidence" and not a.get("expired")]
        if matches:
            art=matches[0]
            return get_artifact_zip(art["id"],token), {
                "run_id":run["id"],"run_url":run["html_url"],
                "run_commit":run["head_sha"],"run_created_at":run["created_at"],
                "run_completed_at":run.get("updated_at"),
                "artifact_id":art["id"],"artifact_digest":art.get("digest")}
    raise ValueError("NO_RECENT_SUCCESSFUL_MAIN_ALPACA_ARTIFACT")

def verified_bars(raw_zip):
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        if z.testzip() is not None: raise ValueError("CORRUPT_SOURCE_ZIP")
        wanted=["soxs/"+s+".csv" for s in ("SOXS","SOXX","QQQ")]
        wanted+=["soxs/alpaca_audit.json","soxs/soxs_forward_audit.json"]
        if any(n not in z.namelist() for n in wanted):
            raise ValueError("MISSING_ORIGINAL_ALPACA_EVIDENCE")
        stored=json.loads(z.read("soxs/soxs_forward_audit.json"))
        if stored.get("status")!="PASS":
            raise ValueError("ORIGINAL_BRIDGE_AUDIT_NOT_PASS")
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in wanted:
                (root/Path(name).name).write_bytes(z.read(name))
            rows, audit=load_verified_alpaca(root)
        if audit["in_memory_snapshot_sha256"] != stored.get("in_memory_snapshot_sha256"):
            raise ValueError("UPSTREAM_BRIDGE_SNAPSHOT_HASH_CHANGED")
        if audit["raw_sha256"]!=stored.get("raw_sha256"):
            raise ValueError("UPSTREAM_RAW_PRICE_HASH_CHANGED")
        if audit["last"] != stored.get("last") or audit["sessions"]!=stored.get("sessions"):
            raise ValueError("BRIDGE_CALENDAR_AUDIT_MISMATCH")
    return rows, audit

def official_factor(series, vintage, secret):
    params={"series_id":series,"api_key":secret,"file_type":"json",
            "observation_start":(vintage-dt.timedelta(days=110)).isoformat(),
            "observation_end":vintage.isoformat(),
            "realtime_start":vintage.isoformat(),"realtime_end":vintage.isoformat()}
    url="https://api.stlouisfed.org/fred/series/observations?"+urlencode(params)
    try:
        with urlopen(Request(url,headers={"User-Agent":"SOXS-v12.9-PIT"}),
                     timeout=25) as response:
            raw=response.read(800001)
        if len(raw)>800000:raise ValueError("FRED_TOO_LARGE")
        obj=json.loads(raw)
        if obj.get("realtime_start")!=vintage.isoformat() or obj.get("realtime_end")!=vintage.isoformat():
            raise ValueError("FRED_VINTAGE_NOT_EXACT")
        clean={}
        for row in obj.get("observations",[]):
            day=dt.date.fromisoformat(row["date"])
            if (day>vintage or dt.date.fromisoformat(row["realtime_start"])>vintage
                or dt.date.fromisoformat(row["realtime_end"])<vintage):
                raise ValueError("FUTURE_OR_REVISED_MACRO")
            if row.get("value") in (None, "."):continue
            value=float(row["value"])
            import math
            if not math.isfinite(value):raise ValueError("BAD_MACRO_NUMBER")
            clean[day]=value
        if not clean: return {"status":"MISSING_ASOF","raw_sha256":digest(raw)}
        last=max(clean)
        age=(vintage-last).days
        stale=14 if series in ("NFCI","ANFCI","NFCICREDIT") else 10
        if age>stale:
            return {"status":"STALE_ASOF","raw_sha256":digest(raw),"observation_date":last.isoformat()}
        record={"status":"DATE_VINTAGE_PASS","observation_date":last.isoformat(),
                "age_calendar_days":age,"value":clean[last],"raw_sha256":digest(raw)}
        if series in ("NFCI","ANFCI","NFCICREDIT"):
            prev=last-dt.timedelta(days=28)
            if prev in clean:
                record["delta4"]=clean[last]-clean[prev]
                record["delta4_status"]="PASS"
            else:
                record["delta4"]=None
                record["delta4_status"]="MISSING_EXACT_28D"
        return record
    except HTTPError as exc:
        return {"status":"FRED_HTTP_ERROR","http_code":exc.code}
    except (URLError,TimeoutError):
        return {"status":"FRED_NETWORK_ERROR"}
    except (ValueError, KeyError, TypeError) as exc:
        return {"status":"FRED_RESPONSE_REJECTED","reason_type":type(exc).__name__}

def calc_signals(macros):
    def delta(series):
        m=macros.get(series,{})
        if m.get("status")=="DATE_VINTAGE_PASS" and m.get("delta4_status")=="PASS":
            return m["delta4"]
        return None
    a,b,c=delta("NFCI"),delta("ANFCI"),delta("NFCICREDIT")
    return {"NFCI_4W_TIGHTEN":a>=.15 if a is not None else None,
            "ANFCI_4W_TIGHTEN":b>=.20 if b is not None else None,
            "CREDIT_4W_TIGHTEN":c>=.15 if c is not None else None,
            "CREDIT_EARLY_SEMI_DIVERGENCE":None,
            "CREDIT_EARLY_SEMI_DIVERGENCE_status":"BLOCKED_V97_FEATURE_PARITY_NOT_CERTIFIED"}

def market_snapshot(rows):
    latest=rows[-1]
    data={"last_close":{s:latest[s+"_close"] for s in ("SOXS","SOXX","QQQ")},
          "last_open":{s:latest[s+"_open"] for s in ("SOXS","SOXX","QQQ")},
          "observation_date":latest["date"],
          "relative_20day_diagnostic_only":None}
    if len(rows)>20:
        a=rows[-21]
        data["relative_20day_diagnostic_only"]=(
            latest["SOXX_close"]/a["SOXX_close"] -
            latest["QQQ_close"]/a["QQQ_close"])
    return data

def archive(record,token):
    path="forward/"+record["session"]+".json"
    url=f"https://api.github.com/repos/{REPO}/contents/"+path
    import urllib.parse
    look=url+"?"+urlencode({"ref":JOURNAL_BRANCH})
    body=(json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    try:
        old=json.loads(gh(look,token))
        existing=base64.b64decode(old["content"])
        if existing==body:return "ALREADY_ARCHIVED_IDENTICAL"
        raise ValueError("IMMUTABLE_JOURNAL_CONFLICT")
    except HTTPError as e:
        if e.code!=404:raise ValueError("JOURNAL_READ_HTTP_"+str(e.code)) from None
    payload={"message":"evidence: append frozen SOXS future date "+record["session"],
             "content":base64.b64encode(body).decode(),
             "branch":JOURNAL_BRANCH}
    try:
        gh(url,token,json.dumps(payload).encode(),method="PUT")
    except HTTPError as e:
        raise ValueError("JOURNAL_WRITE_HTTP_"+str(e.code)) from None
    return "APPENDED_IMMUTABLE_DAILY_RECORD"

def make_record(now_ny,raw_zip,source,fred_key):
    last_expected=last_completed(now_ny)
    rows,audit=verified_bars(raw_zip)
    signal=dt.date.fromisoformat(audit["last"])
    if signal!=last_expected:
        raise ValueError("STALE_OR_MISSING_CURRENT_SESSION")
    if signal>FREEZE and now_ny.date()==signal and now_ny.time()<dt.time(17):
        raise ValueError("NOT_AFTER_COMPLETE_EOD")
    started=dt.datetime.fromisoformat(source["run_created_at"].replace("Z","+00:00"))
    completed_eod=dt.datetime.combine(signal,dt.time(17),tzinfo=NY)
    if started>now_ny.astimezone(dt.timezone.utc):
        raise ValueError("UPSTREAM_RUN_FROM_FUTURE")
    if started<completed_eod.astimezone(dt.timezone.utc):
        raise ValueError("UPSTREAM_RUN_PRECEDES_COMPLETE_EOD")
    vintage=vintage_for(signal)
    macros={}
    if fred_key:
        for series in SERIES:
            macros[series]=official_factor(series,vintage,fred_key)
    else:
        macros={s:{"status":"BLOCKED_NO_FRED_API_KEY"} for s in SERIES}
    complete3=all(macros[s].get("status")=="DATE_VINTAGE_PASS" for s in ("VIXCLS","DGS2","DGS10"))
    complete7=all(macros[s].get("status")=="DATE_VINTAGE_PASS" for s in SERIES)
    row={"schema":"SOXS_v129_prospective_source_locked_v1",
         "freeze_last_researched_session":FREEZE.isoformat(),
         "session":signal.isoformat(),
         "first_seen_utc":now_ny.astimezone(dt.timezone.utc).isoformat(),
         "classification":"FUTURE_PROSPECTIVE" if signal>FREEZE else "BASELINE_ONLY",
         "source_run":source,
         "source_market":{"provider":"Alpaca","feed":"sip","adjustment":"split",
             "session_count":audit["sessions"],
             "in_memory_snapshot_sha256":audit["in_memory_snapshot_sha256"],
             "raw_sha256":audit["raw_sha256"],
             "frozen_anchor_verified":True},
         "market":market_snapshot(rows),
         "macro_alfred":{"cutoff_vintage":vintage.isoformat(),
             "embargo_completed_nyse_sessions":2,
             "intraday_release_certified":False,
             "core3_complete":complete3,"seven_series_complete":complete7,
             "series":macros},
         "signals_research_only":calc_signals(macros),
         "H20_label":"PENDING_NOT_MATURE",
         "frozen_v19_account_L3":"BLOCKED_FROZEN_ENGINE_NOT_IN_DAILY_RUNNER",
         "auto_orders":False,"promotion":"KEEP_V1_9",
         "independent_market_forward":signal>FREEZE,
         "independent_macro_forward":signal>FREEZE and complete7}
    return row

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--local-evidence",default=None,help="For offline dry-run tests only")
    args=parser.parse_args()
    now_ny=dt.datetime.now(NY)
    report={"schema":"SOXS_v129_run_audit","created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
            "orders_enabled":False,"promotion":"KEEP_V1_9"}
    try:
        if args.local_evidence:
            raw=Path(args.local_evidence).read_bytes()
            source={"run_id":38317697933,
                    "run_url":"https://github.com/chengquansen-comments/Quant/actions/runs/38317697933",
                    "run_commit":"OFFLINE_FIXTURE","run_created_at":"2026-10-12T22:42:00Z",
                    "run_completed_at":"2026-10-12T22:50:00Z",
                    "artifact_id":"LOCAL_FIXTURE","artifact_digest":digest(raw)}
        else:
            raw,source=latest_source(os.getenv("GH_TOKEN",""))
        row=make_record(now_ny,raw,source,os.getenv("FRED_API_KEY","").strip())
        report["record"]=row
        if row["classification"]=="BASELINE_ONLY":
            report["status"]="BASELINE_ONLY_DO_NOT_COUNT_AS_OOS"
        elif args.local_evidence:
            report["status"]="OFFLINE_DRY_RUN_NO_ARCHIVE"
        else:
            report["journal_write"]=archive(row,os.getenv("GH_TOKEN",""))
            report["status"]="FUTURE_SOURCE_LOCKED"
        print(json.dumps({"status":report["status"],"session":row["session"],
             "core3":row["macro_alfred"]["core3_complete"],
             "seven":row["macro_alfred"]["seven_series_complete"],
             "trading":False}),flush=True)
    except Exception as exc:
        # Never serialize exception strings that might include credential URLs.
        report["status"]="BLOCKED"
        report["failure_type"]=type(exc).__name__
        if isinstance(exc,ValueError):
            code=str(exc)
            if code in ("NO_RECENT_SUCCESSFUL_MAIN_ALPACA_ARTIFACT",
                        "STALE_OR_MISSING_CURRENT_SESSION","UPSTREAM_RUN_PRECEDES_COMPLETE_EOD",
                        "MISSING_ORIGINAL_ALPACA_EVIDENCE","IMMUTABLE_JOURNAL_CONFLICT",
                        "ORIGINAL_BRIDGE_AUDIT_NOT_PASS"):
                report["failure_code"]=code
        print(json.dumps({"status":"BLOCKED","failure_type":type(exc).__name__,
                          "failure_code":report.get("failure_code")}),flush=True)
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+"\n")
    if report["status"]=="BLOCKED":raise SystemExit(2)

if __name__=="__main__":
    main()
