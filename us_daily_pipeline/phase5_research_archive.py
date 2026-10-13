#!/usr/bin/env python3
"""Immutable daily mixed-asset research evidence archive (never trade orders).

An Actions artifact expires after 90 days. Preserve actual candidate rows,
exclusions, historical-coverage denominator and the human-readable report
as a deterministic gzip event in the repository. Distinct intraday research
revisions receive distinct hashes; repeating the same facts is idempotent.
"""
import gzip
import hashlib
import json
import pathlib
import sys

ROOT=pathlib.Path(__file__).resolve().parent

def archive(root=ROOT):
    folder=root/"output"/"incremental"
    names=("mixed_daily_audit.json","mixed_daily_candidates.json",
           "mixed_daily_exclusions.json","phase5_mixed_research_summary.json")
    data={x:json.loads((folder/x).read_text(encoding="utf-8")) for x in names}
    audit=data[names[0]]
    candidates=data[names[1]]
    excluded=data[names[2]]
    digest=data[names[3]]
    report=(folder/"phase5_mixed_research_report.md").read_text(encoding="utf-8")
    if not report.startswith("# 十套策略｜"):
        raise ValueError("P5_ARCHIVE_GATE: missing verified Chinese ten-strategy report")
    session=digest.get("market_session")
    if not isinstance(session,str) or len(session)!=10 or not session[0:4].isdigit():
        raise ValueError("P5_ARCHIVE_GATE: malformed market session")
    if audit.get("market_session")!=session or audit.get("cohort_sha256")!=digest.get("original_frozen_cohort_sha256"):
        raise ValueError("P5_ARCHIVE_GATE: report and source cohort mismatch")
    if audit.get("model_engine_sha256")!=digest.get("locked_model_sha256"):
        raise ValueError("P5_ARCHIVE_GATE: engine fingerprint mismatch")
    if audit.get("research_candidate_count")!=digest.get("research_candidate_rows") or len(candidates)!=audit["research_candidate_count"]:
        raise ValueError("P5_ARCHIVE_GATE: missing candidate rows")
    if audit.get("excluded_assets")!=digest.get("excluded_in_existing_shards") or len(excluded)!=audit["excluded_assets"]:
        raise ValueError("P5_ARCHIVE_GATE: missing excluded securities")
    if audit.get("probe_only") is not False or audit.get("orders_enabled") is not False:
        raise ValueError("P5_ARCHIVE_GATE: probe or trade-enabled evidence")
    if digest.get("no_orders_or_confirmed_trade_signals") is not True:
        raise ValueError("P5_ARCHIVE_GATE: invalid research provenance")
    if digest.get("frozen_eligible_assets")!=13203:
        raise ValueError("P5_ARCHIVE_GATE: wrong frozen population denominator")
    if not audit["observed_shard_count"]<=64:
        raise ValueError("P5_ARCHIVE_GATE: shard count outside range")
    recent_week=None
    week_path=folder/"recent_week_event_study.json"
    if week_path.is_file():
        recent_week=json.loads(week_path.read_text(encoding="utf-8"))
        if (recent_week.get("market_session")!=session or
            recent_week.get("status")!="PASS_RETROSPECTIVE_FIVE_SESSION_EVENT_STUDY" or
            recent_week.get("input_shards")!=digest["archived_shards"] or
            recent_week.get("source_cohort_sha256")!=audit["cohort_sha256"] or
            recent_week.get("frozen_engine_sha256")!=audit["model_engine_sha256"] or
            recent_week.get("orders_enabled") is not False or
            recent_week.get("portfolio_backtest") is not False or
            recent_week.get("independent_forward_oos") is not False or
            recent_week.get("alpha_verified") is not False):
            raise ValueError("P5_ARCHIVE_GATE: invalid retrospective one-week provenance")
    size_overlay=None
    size_path=folder/"size_filter_audit.json"
    if size_path.is_file():
        size_overlay=json.loads(size_path.read_text(encoding="utf-8"))
        if (size_overlay.get("market_session")!=session or
            size_overlay.get("cohort_sha256")!=audit["cohort_sha256"] or
            size_overlay.get("original_candidates")!=len(candidates) or
            size_overlay.get("orders_enabled") is not False or
            size_overlay.get("original_research_unchanged") is not True):
            raise ValueError("P5_ARCHIVE_GATE: invalid size-filter evidence")
    selected_b=[]
    selected_c=[]
    if size_overlay is not None:
        selected_b=json.loads((folder/"size_filter_b_candidates.json").read_text(encoding="utf-8"))
        selected_c=json.loads((folder/"size_filter_c_candidates.json").read_text(encoding="utf-8"))
        original={(x["asset_id"],x["strategy_id"],x["direction"]) for x in candidates}
        bkeys={(x["asset_id"],x["strategy_id"],x["direction"]) for x in selected_b}
        ckeys={(x["asset_id"],x["strategy_id"],x["direction"]) for x in selected_c}
        if (len(selected_b)!=size_overlay["b_qualified_candidate_count"] or
            len(selected_c)!=size_overlay["c_qualified_candidate_count"] or
            not ckeys.issubset(bkeys) or not bkeys.issubset(original)):
            raise ValueError("P5_ARCHIVE_GATE: filtered candidate identities mismatch")
    payload={
        "schema_version":"1.0","market_session":session,
        "source":"Alpaca SIP split-adjusted OHLCV research proxy",
        "cohort_as_observed_not_historical_membership_PIT":True,
        "original_frozen_asset_cohort":audit["cohort_sha256"],
        "frozen_model_engine_sha256":audit["model_engine_sha256"],
        "full_daily_audit":audit,
        "phase5_coverage_digest":digest,
        "candidate_rows":candidates,"exclusion_rows":excluded,
        "human_readable_report_markdown":report,
        "recent_week_event_study":recent_week,
        "size_liquidity_filter":size_overlay,
        "size_filter_b_candidates":selected_b,"size_filter_c_candidates":selected_c,
        "orders_enabled":False,"confirmed_trade_signals":False,
        "retrospective_constituent_PIT":False,
        "independent_forward_oos":False,
    }
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,
                   separators=(",",":"),allow_nan=False).encode()
    sha=hashlib.sha256(raw).hexdigest()
    zipped=gzip.compress(raw,mtime=0,compresslevel=9)
    dest=root/"history_research_snapshots"/session[:4]/session[5:7]/session[8:10]
    dest.mkdir(parents=True,exist_ok=True)
    file=dest/("research_"+session+"_"+sha[:16]+".json.gz")
    if file.exists() and file.read_bytes()!=zipped:
        raise ValueError("P5_ARCHIVE_GATE: immutable report collision")
    file.write_bytes(zipped)
    evidence={"status":"ARCHIVED_RESEARCH_ONLY",
              "market_session":session,
              "archive_path":str(file.relative_to(root)),
              "payload_sha256":sha,
              "frozen_cohort_size":13203,
              "observed_shards":digest["archived_shards"],
              "same_session_screened_assets":digest["screened_same_session_assets"],
              "research_candidates":len(candidates),
              "compressed_bytes":len(zipped),
              "live_orders_enabled":False,
              "historical_unbiased_claim":False,
              "future_oos_claim":False}
    (folder/"phase5_research_archive_audit.json").write_text(
        json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf-8")
    print("US_PHASE5_RESEARCH_ARCHIVE "+json.dumps(evidence,ensure_ascii=False),flush=True)
    return evidence

if __name__=="__main__":
    try:archive()
    except Exception as exc:
        print("US_PHASE5_RESEARCH_ARCHIVE_FAILED "+type(exc).__name__+":"+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
