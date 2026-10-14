#!/usr/bin/env python3
"""One Windows SIP source shared by SOXS and US 64-shard daily research.

SOXS, SOXX, QQQ, SPY bars come from the single already routed Alpaca SIP
source. Separate 64-shard daily research cannot be replaced by four ETFs.
This script preserves first-published prospective signals before outcomes.
"""
import json
import os
import pathlib
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parent
PHASES=(
    "history_daily_incremental.py",
    "recent_week_event_study.py",
    "nasdaq_size_evidence.py",
    "size_liquidity_filter.py",
    "phase5_mixed_research_digest.py",
    "phase5_research_archive.py",
    "phase7_signal_broadcast.py",
    "phase6_forward_seal.py",
)
SOURCES=(
    "us_daily_pipeline/history_updates",
    "us_daily_pipeline/history_research_snapshots",
    "us_daily_pipeline/size_filter_evidence",
    "us_daily_pipeline/signal_broadcasts",
    "us_daily_pipeline/forward_signals",
    "us_daily_pipeline/forward_outcomes",
)

def run_cmd(cmd,root,env=None):
    print("US_JOINT_RUN",json.dumps(cmd),flush=True)
    subprocess.run(cmd,cwd=root,env=env,check=True)

def read_audit(root,p):
    f=root/"us_daily_pipeline"/"output"/p
    if not f.is_file():raise ValueError("US_JOINT_GATE: missing audit "+str(p))
    return json.loads(f.read_text(encoding="utf-8"))

def verify_shared(root):
    shared=read_audit(root,"unified_sip_route_audit.json")
    soxs=read_audit(root,"soxs/soxs_forward_audit.json")
    monitor=read_audit(root,"soxs/soxs_monitor_indicators.json")
    if (shared.get("status")!="PASS_SAME_SIP_SOURCE_ROUTED" or
        shared.get("feed")!="sip" or shared.get("adjustment")!="split" or
        shared.get("qqq_reused_identical_bytes") is not True or
        shared.get("source_symbols")!=["SOXS","SOXX","QQQ","SPY"] or
        shared.get("us_13203_asset_collection_complete") is not False or
        soxs.get("status")!="PASS" or monitor.get("status")!="PASS" or
        soxs.get("last")!=shared["market_session"] or
        monitor.get("latest_daily_session")!=shared["market_session"] or
        any(x.get("orders_enabled") is not False for x in (shared,soxs,monitor))):
        raise ValueError("US_JOINT_GATE: shared SOXS SIP audit failed")
    return shared

def verify_full(root,session):
    inc=read_audit(root,"incremental/mixed_daily_audit.json")
    rec=read_audit(root,"incremental/recent_week_event_study.json")
    size=read_audit(root,"incremental/size_filter_audit.json")
    digest=read_audit(root,"incremental/phase5_mixed_research_summary.json")
    archive=read_audit(root,"incremental/phase5_research_archive_audit.json")
    broadcast=read_audit(root,"broadcast/broadcast_audit.json")
    prospective=read_audit(root,"forward_oos/phase6_signal_gate_audit.json")
    mature=read_audit(root,"forward_oos/phase6_maturity_audit.json")
    if (inc.get("market_session")!=session or
        inc.get("observed_shard_count")!=64 or
        inc.get("source_bar_adjustment")!="split" or
        inc.get("orders_enabled") is not False or
        inc.get("registered_independent_oos") is not False or
        inc.get("original_universe_is_historical_PIT") is not False):
        raise ValueError("US_JOINT_GATE: incomplete or non-SIP US research")
    if (rec.get("status")!="PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY" or
        rec.get("market_session")!=session or rec.get("input_shards")!=64 or
        rec.get("orders_enabled") is not False or rec.get("alpha_verified") is not False):
        raise ValueError("US_JOINT_GATE: retrospective event audit failed")
    if (size.get("market_session")!=session or
        size.get("orders_enabled") is not False or
        size.get("original_candidates")!=inc["research_candidate_count"] or
        size.get("b_qualified_candidate_count",0)>inc["research_candidate_count"] or
        size.get("c_qualified_candidate_count",0)>size.get("b_qualified_candidate_count",-1) or
        size.get("historical_ab_c_results")!="BLOCKED_PIT_CAP_HISTORY_NOT_VERIFIED"):
        raise ValueError("US_JOINT_GATE: size and ordinary-share filter failed")
    if (digest.get("frozen_eligible_assets")!=13203 or
        digest.get("research_candidate_rows")!=inc["research_candidate_count"] or
        digest.get("not_yet_in_historical_shards",0)+digest.get("history_shard_assets",0)!=13203 or
        archive.get("research_candidates")!=inc["research_candidate_count"] or
        archive.get("live_orders_enabled") is not False):
        raise ValueError("US_JOINT_GATE: archived mixed universe invalid")
    if (broadcast.get("market_session")!=session or
        broadcast.get("total_candidates")!=inc["research_candidate_count"] or
        any(x.get("orders_enabled") is not False for x in (broadcast,prospective,mature)) or
        mature.get("alpha_verified") is not False):
        raise ValueError("US_JOINT_GATE: prospective/broadcast safety proof missing")
    return {"status":"PASS_SHARED_SOURCE_AND_US_64_SHARDS",
        "market_session":session,"raw":inc["research_candidate_count"],
        "b":size["b_qualified_candidate_count"],
        "c":size["c_qualified_candidate_count"],
        "screened":inc["current_session_screened_assets"],
        "orders_enabled":False,"alpha_verified":False}

def git_env(source):
    import base64
    if not source.get("GITHUB_TOKEN"):raise RuntimeError("US_JOINT_GIT_GATE: missing token")
    env=dict(source)
    auth=base64.b64encode(("x-access-token:"+source["GITHUB_TOKEN"]).encode()).decode()
    env.update({"GIT_CONFIG_COUNT":"1",
        "GIT_CONFIG_KEY_0":"http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0":"AUTHORIZATION: basic "+auth})
    return env

def persist(root,paths,name,env,runner=run_cmd):
    if env.get("GITHUB_REF")!="refs/heads/main":
        print("US_JOINT_GIT_SKIP_NOT_MAIN",name,flush=True)
        return False
    selected=[p for p in paths if (root/p).exists()]
    if not selected:return False
    secure=git_env(env)
    runner(["git","config","user.name","github-actions[bot]"],root,secure)
    runner(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"],root,secure)
    runner(["git","add","--",*selected],root,secure)
    if subprocess.run(["git","diff","--cached","--quiet"],cwd=root,env=secure).returncode==0:
        print("US_JOINT_ARCHIVE_ALREADY_PRESENT",name,flush=True)
        return False
    runner(["git","commit","-m","Seal joint Windows US evidence "+name+" [skip ci]"],root,secure)
    for i in range(3):
        try:
            runner(["git","pull","--rebase","origin","main"],root,secure)
            runner(["git","push","origin","HEAD:main"],root,secure)
            print("US_JOINT_ARCHIVE_PUSH_PASS",name,flush=True)
            return True
        except subprocess.CalledProcessError:
            subprocess.run(["git","rebase","--abort"],cwd=root,env=secure,check=False)
            if i==2:raise
    return False

def main(root=None,mode="shared_only",environ=None,runner=run_cmd):
    root=pathlib.Path(root or ROOT.parent)
    env=dict(os.environ if environ is None else environ)
    shared=verify_shared(root)
    print("US_JOINT_SHARED_SIP_PASS "+shared["market_session"],flush=True)
    if mode=="shared_only":
        return {"status":"PASS_SHARED_ONLY_US_FULL_NOT_RUN",
                "market_session":shared["market_session"],
                "orders_enabled":False}
    if mode!="full":raise ValueError("US_JOINT_GATE: invalid mode")
    if not env.get("APCA_API_KEY_ID") or not env.get("APCA_API_SECRET_KEY"):
        raise ValueError("US_JOINT_GATE: no authenticated Alpaca SIP credentials")
    env["US_SHARED_SIP_DIR"]=str(root/"us_daily_pipeline"/"output"/"us_market")
    env["US_INCREMENTAL_VERIFY_SAME_SESSION"]="0"
    for script in PHASES:
        runner([sys.executable,"-u",str(root/"us_daily_pipeline"/script)],root,env)
    persist(root,("us_daily_pipeline/forward_signals",),
            "forward_first_publication",env,runner)
    runner([sys.executable,"-u",str(root/"us_daily_pipeline"/
                    "phase6_forward_outcomes.py")],root,env)
    result=verify_full(root,shared["market_session"])
    persist(root,SOURCES,"full_daily_archive",env,runner)
    for script in ("phase7_publish_github_signal.py","phase8_publish_recent_week.py"):
        runner([sys.executable,"-u",str(root/"us_daily_pipeline"/script)],root,env)
    print("US_SOXS_UNIFIED_WINDOWS_DAILY_PASS "+json.dumps(result),flush=True)
    return result

if __name__=="__main__":
    try:
        main(mode=sys.argv[1] if len(sys.argv)>1 else "shared_only")
    except Exception as e:
        print("US_SOXS_UNIFIED_WINDOWS_FAILED "+type(e).__name__+": "+str(e),
              file=sys.stderr,flush=True)
        sys.exit(2)
