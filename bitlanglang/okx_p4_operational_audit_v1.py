#!/usr/bin/env python3
"""Bitlanglang P4: auditable GitHub schedule and 5m market-observer journal.

Offline, read-only, zero exchange API calls. Workflow-run creation time is NOT
the nominal cron slot, so missing individual 5m slot IDs cannot be certified
from GitHub metadata. Report count shortfall and observed gaps as estimates.
NO TRADE, no simulation, no monitoring outside gates.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import sys

UTC = dt.timezone.utc
STEP_MS = 300_000
EXPECTED_DAILY_DISPATCHES = 288
# First default-branch schedule was introduced by commit 915a93d1e on
# 2026-10-13T13:35:09Z. The first cron slot after activation is 13:36 UTC.
# Full 288/day expected only starting the NEXT complete UTC day.
ACTIVATED_AT_UTC = dt.datetime(2026,10,13,13,35,9,tzinfo=UTC)
VERSION = "bitlanglang-okx-p4-operational-audit-v1.1"

class AuditError(ValueError):
    pass

def _day(value):
    try:
        day = dt.date.fromisoformat(value)
        if day.isoformat()!=value:
            raise ValueError("not strict ISO")
        return day
    except (ValueError,TypeError) as exc:
        raise AuditError("INVALID_DAY_YYYY_MM_DD") from exc

def _timestamp(s):
    try:
        result = dt.datetime.fromisoformat(s.replace("Z","+00:00"))
        if result.tzinfo is None:
            raise ValueError("missing offset")
        return result.astimezone(UTC)
    except (TypeError,AttributeError,ValueError) as exc:
        raise AuditError("INVALID_OFFSET_AWARE_TIMESTAMP") from exc

def expected_dispatches(day):
    """Return exact cron slots after initial default-branch activation.

    This counts the expected GitHub-created schedule ticks, NOT successful
    5m market API scans. A later disabled/reconfigured schedule would need
    a new explicitly recorded activation range.
    """
    start=dt.datetime.combine(day,dt.time(hour=0,minute=1),UTC)
    end=dt.datetime.combine(day+dt.timedelta(days=1),dt.time(),UTC)
    first=max(start,ACTIVATED_AT_UTC)
    slots=[]
    for i in range(EXPECTED_DAILY_DISPATCHES):
        slot=start+dt.timedelta(minutes=5*i)
        if first<=slot<end:
            slots.append(slot)
    return slots

def _validate_runs(runs,day):
    if not isinstance(runs,list):
        raise AuditError("GITHUB_WORKFLOW_RUNS_NOT_LIST")
    seen=set()
    selected=[]
    foreign=0
    for run in runs:
        if not isinstance(run,dict):
            raise AuditError("INVALID_GITHUB_RUN")
        rid=run.get("id")
        if type(rid) is not int or rid<=0:
            raise AuditError("INVALID_GITHUB_RUN_ID")
        if rid in seen:
            raise AuditError("DUPLICATE_GITHUB_RUN_ID_IN_PAGINATION")
        seen.add(rid)
        event=run.get("event")
        when=_timestamp(run.get("created_at"))
        if event!="schedule":
            foreign+=1
            continue
        if when.date()!=day:
            raise AuditError("GITHUB_RUN_CREATED_OUTSIDE_REQUESTED_DAY")
        if run.get("status") not in ("completed","queued","in_progress","pending","waiting","requested"):
            raise AuditError("INVALID_GITHUB_RUN_STATUS")
        if run["status"]=="completed" and run.get("conclusion") not in (
                "success","failure","cancelled","timed_out",
                "action_required","skipped","neutral","stale"):
            raise AuditError("INVALID_GITHUB_RUN_CONCLUSION")
        selected.append((when,rid,run))
    selected.sort()
    return selected,foreign

def _parse_journal(journal,day):
    if not isinstance(journal,list):
        raise AuditError("BAD_OBSERVER_JOURNAL_INPUT")
    audited=[]
    fingerprints=set()
    duplicates=0
    for row in journal:
        if not isinstance(row,dict):
            raise AuditError("BAD_OBSERVER_JOURNAL_ROW")
        if row.get("trade_signal_count")!=0:
            raise AuditError("NONZERO_TRADE_SIGNAL_IN_READONLY_JOURNAL")
        observed=_timestamp(row.get("observed_at_utc"))
        closed=row.get("latest_closed_bar_ms")
        if type(closed) is not int or closed < 0 or closed%STEP_MS:
            raise AuditError("INVALID_CLOSED_5M_BAR_BOUNDARY")
        candle=dt.datetime.fromtimestamp((closed+STEP_MS)/1000,UTC)
        if candle.date()!=day:
            raise AuditError("OBSERVER_JOURNAL_CANDLE_OUTSIDE_REQUESTED_DAY")
        if row.get("status") not in (
            "OKX_5M_RESEARCH_ONLY","FAIL_CLOSED_PARTIAL_5M_DATA"):
            raise AuditError("INVALID_JOURNAL_5M_STATUS")
        if observed.timestamp()*1000 < closed+STEP_MS:
            raise AuditError("OBSERVATION_BEFORE_5M_CANDLE_FINISHED")
        if not isinstance(row.get("turns",[]),list) or not isinstance(
                row.get("on_time"),bool):
            raise AuditError("INVALID_JOURNAL_CANDLE_METADATA")
        for field in ("daily_5m_research_overlap","p3_risk_geometry_pass"):
            if not isinstance(row.get(field,[]),list):
                raise AuditError("INVALID_JOURNAL_RESEARCH_SIGNAL_LIST")
        for item in row.get("p3_audits",[]):
            if not isinstance(item,dict) or item.get("eligible_for_trade") is not False:
                raise AuditError("P3_JOURNAL_MUST_BE_NO_TRADE")
        fingerprint=(closed,row["status"])
        if fingerprint in fingerprints:
            duplicates+=1
            continue
        fingerprints.add(fingerprint)
        audited.append((closed,row))
    audited.sort()
    return audited,duplicates

def audit(day,runs,journal):
    target=_day(day)
    jobs,excluded=_validate_runs(runs,target)
    observed,duplicate_rows=_parse_journal(journal,target)
    expected_slots=expected_dispatches(target)
    expected_count=len(expected_slots)
    statuses={}
    scheduled_times=[]
    for when,_,row in jobs:
        state=(row.get("conclusion") if row["status"]=="completed"
               else row["status"])
        statuses[state]=statuses.get(state,0)+1
        scheduled_times.append(when)
    gaps=[round((b-a).total_seconds()/60,3)
          for a,b in zip(scheduled_times,scheduled_times[1:])]
    # GitHub timestamp is task creation, not guaranteed original cron tick.
    # Call the difference an empirical dispatch-count shortfall, never prove
    # precisely which clock ticks were missed.
    shortfall=max(0,expected_count-len(jobs))
    bars=[x for x,_ in observed]
    missing_in_observation=[
        max(0,(b-a)//STEP_MS-1) for a,b in zip(bars,bars[1:])]
    late=0
    observer_fail=0
    dedup={}
    p3={}
    state_events=[]
    prior_state=None
    for ms,row in observed:
        late+=not row.get("on_time",False)
        observer_fail+=row["status"]!="OKX_5M_RESEARCH_ONLY"
        now=row.get("status")
        if now!=prior_state:
            state_events.append({"closed_5m_bar_ms":ms,
                                 "from":prior_state,"to":now})
            prior_state=now
        for sym in row.get("daily_5m_research_overlap",[]):
            if not isinstance(sym,str) or not sym.endswith("USDT"):
                raise AuditError("BAD_RESEARCH_SYMBOL")
            key=f"{ms}|{sym}"
            dedup.setdefault(key,{"closed_5m_bar_ms":ms,"symbol":sym,
                                  "classification":"P1_AND_5M_RESEARCH_NOT_TRADE"})
        for sym in row.get("p3_risk_geometry_pass",[]):
            if not isinstance(sym,str) or not sym.endswith("USDT"):
                raise AuditError("BAD_P3_SYMBOL")
            key=f"{ms}|{sym}"
            p3.setdefault(key,{"closed_5m_bar_ms":ms,"symbol":sym,
                               "classification":"P3_RETROSPECTIVE_NOT_EXECUTABLE"})
    dispatch_count=len(jobs)
    return {
        "version":VERSION,"audit_utc_day":day,
        "status":"AUDITED_WITH_EVIDENCE_LIMITS",
        "source":"GITHUB_SCHEDULED_WORKFLOW_RUNS_AND_ISOLATED_OKX_5M_RESEARCH_JOURNAL",
        "expected_cron_dispatches":expected_count,
        "original_daily_cron_slots":EXPECTED_DAILY_DISPATCHES,
        "schedule_first_enabled_utc":ACTIVATED_AT_UTC.isoformat(),
        "expected_first_cron_utc":expected_slots[0].isoformat() if expected_slots else None,
        "expected_last_cron_utc":expected_slots[-1].isoformat() if expected_slots else None,
        "observed_scheduled_workflow_runs":dispatch_count,
        "dispatch_count_coverage_pct":round(
            100*dispatch_count/expected_count,3) if expected_count else None,
        "dispatch_count_shortfall_lower_bound":shortfall,
        "dispatch_creation_time_is_not_nominal_cron_slot":True,
        "individual_missed_cron_slots_unverifiable":True,
        "max_observed_inter_run_gap_minutes":max(gaps) if gaps else None,
        "intervals_between_created_runs_over_7_minutes":sum(x>7 for x in gaps),
        "github_run_outcome_counts":statuses,
        "excluded_push_or_manual_runs":excluded,
        "five_minute_observation_records":len(observed),
        "duplicate_observer_rows_suppressed":duplicate_rows,
        "observed_closed_bar_gaps_internal_only":sum(missing_in_observation),
        "unobserved_bar_gaps_at_start_or_end_unknown":True,
        "late_or_not_new_observation_rows":late,
        "observer_fail_closed_rows":observer_fail,
        "p1_and_5m_research_confluences_deduplicated":list(dedup.values()),
        "p3_retrospective_geometry_passes_deduplicated":list(p3.values()),
        "observer_state_transitions":state_events,
        "paused_vs_5m_active_cannot_be_reconstructed_from_runs_alone":True,
        "no_observation_does_not_prove_market_data_failure":True,
        "trade_signal_count":0,"permitted_real_order":False,
        "binance_paper_ledger_touched":False,
        "historical_trade_replay_or_backfill":False,
        "strategy_market_season_and_three_gate_unchanged":True,
    }

def markdown(report):
    states=report["github_run_outcome_counts"]
    return "\n".join([
        "# Bit浪浪｜GitHub 5分钟监控运行质量日报",
        "",
        f"UTC日期：**{report['audit_utc_day']}**；**只读，NO TRADE**。",
        "",
        "| 运行指标 | 实际记录 |",
        "|---|---|",
        f"| 计划每5分钟调度次数 | {report['expected_cron_dispatches']} |",
        f"| GitHub实际创建的定时运行 | {report['observed_scheduled_workflow_runs']} |",
        f"| 调度创建次数覆盖率 | {report['dispatch_count_coverage_pct']}%（无预定时刻则不适用） |",
        f"| GitHub首次计划启用 | {report['schedule_first_enabled_utc']} |",
        f"| 当日第一个应触发时刻 | {report['expected_first_cron_utc']} |",
        f"| 调度次数缺口下界 | {report['dispatch_count_shortfall_lower_bound']} |",
        f"| GitHub最长相邻创建时间间隔 | {report['max_observed_inter_run_gap_minutes']} 分钟 |",
        f"| GitHub已创建运行结果 | {json.dumps(states,ensure_ascii=False,sort_keys=True)} |",
        f"| 可验证5分钟实际行情观察记录 | {report['five_minute_observation_records']} |",
        f"| 已记录期间内部K线间隔缺口 | {report['observed_closed_bar_gaps_internal_only']} |",
        f"| 晚到或非新K线观察记录 | {report['late_or_not_new_observation_rows']} |",
        f"| 被明确拒绝的行情观察记录 | {report['observer_fail_closed_rows']} |",
        f"| P1+5m研究交集(去重) | {len(report['p1_and_5m_research_confluences_deduplicated'])} |",
        f"| P3历史风险几何通过(去重) | {len(report['p3_retrospective_geometry_passes_deduplicated'])} |",
        "",
        "**解释：** GitHub运行的创建时间不是严格的原定cron时刻，因此无法从它精确判定某一个5分钟槽位是否被跳过；覆盖率是**运行创建次数口径**。",
        "没有实际5分钟K线观察日志，可能是市场季节或三硬门槛本来就没过、日线未就绪，也可能是调度/采集问题；没有逐次门控日志时**不能**把它直接叫作行情漏采。",
        "不能根据当天第一个或最后一个记录外推完整的连续市场监控；GitHub Actions不是可靠的5分钟实时SLA。",
        "",
        "**NO TRADE**：观察、交集、风险几何全部研究用途；不启用模拟/实盘，不触碰Binance HALTED账本。",
        "",
    ])+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--date",required=True)
    p.add_argument("--runs-json",required=True)
    p.add_argument("--journal-ndjson")
    p.add_argument("--out-dir",required=True)
    a=p.parse_args()
    destination=pathlib.Path(a.out_dir)
    destination.mkdir(parents=True,exist_ok=True)
    try:
        raw=json.loads(pathlib.Path(a.runs_json).read_text("utf8"))
        if not isinstance(raw,list):
            raise AuditError("GITHUB_RUN_INPUT_MUST_BE_ARRAY")
        journal=[]
        if a.journal_ndjson and pathlib.Path(a.journal_ndjson).is_file():
            for line in pathlib.Path(a.journal_ndjson).read_text("utf8").splitlines():
                if line.strip():journal.append(json.loads(line))
        report=audit(a.date,raw,journal)
    except (ValueError,TypeError,KeyError) as exc:
        report={"version":VERSION,"status":"FAIL_CLOSED_AUDIT",
                "audit_utc_day":a.date,
                "error":f"{type(exc).__name__}: {exc}",
                "trade_signal_count":0,"permitted_real_order":False}
    (destination/"p4.json").write_text(json.dumps(report,ensure_ascii=False,
                                                   indent=2,sort_keys=True)+"\n","utf8")
    if report["status"]=="FAIL_CLOSED_AUDIT":
        (destination/"p4.md").write_text("# Bit浪浪 P4｜审计数据不可信\n\n"+
                str(report["error"])+"\n\nNO TRADE\n","utf8")
        print("P4_FAIL_CLOSED",report["error"])
        sys.exit(3)
    (destination/"p4.md").write_text(markdown(report),"utf8")
    print("P4_OK",a.date,"scheduled_runs",report["observed_scheduled_workflow_runs"],
          "observed_bars",report["five_minute_observation_records"])

if __name__=="__main__":
    main()
