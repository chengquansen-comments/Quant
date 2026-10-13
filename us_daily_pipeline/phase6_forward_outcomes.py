#!/usr/bin/env python3
"""Mature ONLY already-sealed future signals; never reconstruct past signals.

Prices are next NYSE session's observed split-adjusted opening, nth NYSE
session close and date-matched same-direction SPY gross benchmark. 15bp/side
hypothetical costs are NEW unvalidated assumptions, not actual fills.
Missing price bars are censored, never forward-filled or treated as losses.
No trades, no OOS Alpha approval even once sample gates are numerically met.
"""
import collections
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import statistics
import sys
from zoneinfo import ZoneInfo

import exchange_calendars as xc

import history_daily_incremental as incremental
import history_shard_batch as history
import phase6_forward_seal as seal

ROOT=pathlib.Path(__file__).resolve().parent
MAX_EVENTS=300000

def load_sealed(root=ROOT):
    lock=seal.load_lock(root)
    files=sorted((root/"forward_signals").glob("*/*/*/signal_*.json.gz"))
    events=[]
    seen_dates=set()
    seen_ids=set()
    for file in files:
        plain=gzip.decompress(file.read_bytes())
        sha=hashlib.sha256(plain).hexdigest()
        if not file.name.endswith(sha[:16]+".json.gz"):
            raise ValueError("P6_OUTCOME_GATE: corrupted forward event SHA")
        x=json.loads(plain)
        day=x.get("signal_session")
        if not isinstance(day,str) or day<seal.FIRST_SESSION:
            raise ValueError("P6_OUTCOME_GATE: pre-registration/backfilled session forbidden")
        if file.parent.parts[-3:]!=(day[:4],day[5:7],day[8:10]):
            raise ValueError("P6_OUTCOME_GATE: signal date path mismatch")
        if day in seen_dates:
            raise ValueError("P6_OUTCOME_GATE: competing first-published events for one session")
        seen_dates.add(day)
        early,cutoff,next_session=seal.session_windows(day)
        recorded=dt.datetime.fromisoformat(x["captured_at_utc"].replace("Z","+00:00"))
        if recorded.tzinfo is None or not early<=recorded<cutoff:
            raise ValueError("P6_OUTCOME_GATE: signal not sealed before next open")
        if (x.get("protocol_id")!=lock["protocol_id"] or
            x.get("protocol_git_blob_sha")!=seal.LOCKED_PROTOCOL_BLOB or
            x.get("next_entry_session")!=next_session or
            x.get("orders_enabled") is not False or
            x.get("actual_trade_execution") is not False or
            x.get("alpha_verified") is not False or
            x.get("not_historical_survivorship_free") is not True):
            raise ValueError("P6_OUTCOME_GATE: signal protocol/execution flags altered")
        audit=x.get("research_coverage",{})
        if audit.get("frozen_eligible_assets")!=13203 or audit.get("archived_shards",0)>64:
            raise ValueError("P6_OUTCOME_GATE: source coverage invalid")
        ids=set()
        for ev in x["candidate_events"]:
            if (ev.get("signal_session")!=day or
                ev.get("direction") not in ("LONG","SHORT") or
                ev.get("not_a_trade") is not True or
                ev.get("orders_enabled") is not False):
                raise ValueError("P6_OUTCOME_GATE: malformed forward event")
            expected=hashlib.sha256("|".join((
                lock["protocol_id"],day,ev["asset_id"],ev["strategy_id"],
                ev["direction"])).encode()).hexdigest()
            if ev.get("event_id")!=expected or expected in seen_ids:
                raise ValueError("P6_OUTCOME_GATE: modified/duplicate event identity")
            ids.add(ev["asset_id"])
            seen_ids.add(expected)
            events.append(dict(ev,next_entry_session=next_session,
                               origin_signal_archive_sha256=sha))
        if len(ids)>audit.get("screened_same_session_assets",0):
            raise ValueError("P6_OUTCOME_GATE: signals exceed actually screened assets")
        if len(events)>MAX_EVENTS:
            raise ValueError("P6_OUTCOME_GATE: prospective event budget exceeded")
    return events,seen_dates,lock

def clean_bars(rows):
    result={}
    for x in rows:
        if isinstance(x,list):
            d,o,h,l,c,v=x
        elif isinstance(x,dict):
            d,o,h,l,c,v=(x[k] for k in
                         ("date","open","high","low","close","volume"))
        else:raise ValueError("P6_PRICE_GATE: malformed price row")
        if d in result:raise ValueError("P6_PRICE_GATE: duplicate market session bar")
        if not(0<float(l)<=min(float(o),float(c))<=max(float(o),float(c))<=float(h)):
            raise ValueError("P6_PRICE_GATE: invalid OHLCV")
        result[d]={"open":float(o),"close":float(c)}
    return result

def evaluate(events,prices_by_id,spy_rows,market_session,protocol):
    """Pure, testable prospective maturity calculation without any web access."""
    cal=xc.get_calendar("XNYS")
    cal.date_to_session(market_session,direction="none")
    benchmark=clean_bars(spy_rows)
    per_id={ident:clean_bars(rows) for ident,rows in prices_by_id.items()}
    horizons=tuple(protocol["horizons_trading_sessions_after_signal"])
    result=[]
    for event in events:
        signal=event["signal_session"]
        next_session=event["next_entry_session"]
        expected=cal.next_session(cal.date_to_session(signal,direction="none")).date().isoformat()
        if expected!=next_session:
            raise ValueError("P6_OUTCOME_GATE: wrong precommitted next-session entry")
        direction=1 if event["direction"]=="LONG" else -1
        observed=per_id.get(event["asset_id"],{})
        if signal>market_session:
            raise ValueError("P6_OUTCOME_GATE: future event in observed ledger")
        entry=observed.get(expected)
        spy_entry=benchmark.get(expected)
        outcome=dict(event,horizons={},actual_trade=False,orders_enabled=False)
        for horizon in horizons:
            exit_date=cal.session_offset(cal.date_to_session(signal,direction="none"),horizon).date().isoformat()
            stage={"exit_session":exit_date}
            if exit_date>market_session:
                stage["status"]="PENDING_NOT_MATURED"
            elif entry is None or entry["open"]<=0:
                stage["status"]="CENSORED_MISSING_NEXT_ENTRY_OPEN_NO_DELAYED_ENTRY"
            elif observed.get(exit_date) is None:
                stage["status"]="CENSORED_MISSING_EXACT_EXIT_SESSION"
            elif spy_entry is None or benchmark.get(exit_date) is None:
                stage["status"]="CENSORED_MISSING_DATE_MATCHED_SPY"
            else:
                exitrow=observed[exit_date]
                gross=direction*(exitrow["close"]/entry["open"]-1)
                net=gross-2*protocol["cost_bps_each_side"]/10000
                benchmark_gross=direction*(
                    benchmark[exit_date]["close"]/spy_entry["open"]-1)
                stage.update({"status":"MATURED_MATCHED_RESEARCH_ONLY",
                    "entry_session":expected,"entry_open":entry["open"],
                    "exit_close":exitrow["close"],
                    "spy_entry_open":spy_entry["open"],
                    "spy_exit_close":benchmark[exit_date]["close"],
                    "hypothetical_gross_return":round(gross,8),
                    "hypothetical_net_15bp_each_side":round(net,8),
                    "matched_direction_spy_gross":round(benchmark_gross,8),
                    "net_minus_spy_gross":round(net-benchmark_gross,8)})
            outcome["horizons"][str(horizon)]=stage
        result.append(outcome)
    return result

def summarize(outcomes,days,protocol,latest):
    horizon="20"
    records=collections.defaultdict(list)
    counter=collections.Counter()
    for event in outcomes:
        stage=event["horizons"][horizon]
        counter[stage["status"]]+=1
        if stage["status"]=="MATURED_MATCHED_RESEARCH_ONLY":
            records[event["strategy_id"]].append(event)
    elapsed=len(xc.get_calendar("XNYS").sessions_in_range(
        seal.FIRST_SESSION,latest)) if latest>=seal.FIRST_SESSION else 0
    measures={}
    for strategy,items in sorted(records.items()):
        items=sorted(items,key=lambda x:(x["asset_id"],x["signal_session"],
                                       x["event_id"]))
        nonoverlap=[]
        latest_exit={}
        for ev in items:
            identifier=ev["asset_id"]
            if ev["signal_session"]<=latest_exit.get(identifier,""):
                continue
            nonoverlap.append(ev)
            latest_exit[identifier]=ev["horizons"][horizon]["exit_session"]
        values=[v["horizons"][horizon]["net_minus_spy_gross"] for v in items]
        uncorrelated=[v["horizons"][horizon]["net_minus_spy_gross"] for v in nonoverlap]
        measures[strategy]={
            "matured_matched":len(items),"nonoverlap_per_asset":len(nonoverlap),
            "exploratory_mean_net_minus_spy_gross":round(statistics.mean(values),8) if values else None,
            "exploratory_mean_nonoverlap_net_minus_spy_gross":round(statistics.mean(uncorrelated),8) if uncorrelated else None,
            "minimum_maturity_sample_gate":(elapsed>=protocol["minimum_prospective_sessions"] and
                len(nonoverlap)>=protocol["minimum_matured_nonoverlap_per_strategy"]),
            "alpha_approved":False}
    return {
        "first_signal_session":seal.FIRST_SESSION,
        "latest_complete_market_session":latest,
        "observed_prospective_signal_sessions":len(days),
        "calendar_sessions_elapsed_since_registration":elapsed,
        "candidate_events":len(outcomes),"primary_horizon":20,
        "primary_horizon_status_counts":dict(counter),
        "per_strategy_descriptive_only":measures,
        "alpha_verified":False,"orders_enabled":False,
        "limitations":[
            "Historic backfilled signals are prohibited: only first-published dated snapshots.",
            "Research cost 15bp per side is a hypothesis, not a realized fill.",
            "SPY matched-direction gross benchmark is not a causal Alpha proof.",
            "Same ticker correlated signals and cross-ticker market dependence remain.",
            "Incomplete sector/security-type coverage, missing SPY or symbol bars are censored.",
            "Survivorship-free historical constituents and dividends are unavailable."
        ]}

def run(root=ROOT,env=None,now=None):
    env=dict(os.environ if env is None else env)
    now=now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:raise ValueError("P6_OUTCOME_GATE: naive clock")
    latest=incremental.latest_completed_session(now)
    events,days,protocol=load_sealed(root)
    out=root/"output"/"forward_oos"
    out.mkdir(parents=True,exist_ok=True)
    if not events:
        result={"status":"WAITING_FOR_FIRST_PUBLISHED_FUTURE_EVENTS",
            "asof_session":latest,"prospective_event_count":0,
            "registered_first_signal_session":seal.FIRST_SESSION,
            "matured_20d_events":0,"alpha_verified":False,"orders_enabled":False}
        (out/"phase6_maturity_audit.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        print("P6_FORWARD_MATURITY "+json.dumps(result),flush=True)
        return result
    state,baselines,digest=incremental.load_bases(root)
    edits=incremental.load_delta_archives(root,digest)
    incremental.replay(state,baselines,edits)
    required={x["asset_id"] for x in events}
    by_id={}
    for sid,shard in state.items():
        for a in shard["selection"]:
            if a["asset_id"] in required:
                by_id[a["asset_id"]]=shard["data"][a["symbol"]]
    spy=None
    for shard in state.values():
        if "SPY" in shard["data"]:
            spy=shard["data"]["SPY"]
            break
    spy_calls=0
    if spy is None:
        key=env.get("APCA_API_KEY_ID")
        secret=env.get("APCA_API_SECRET_KEY")
        if not key or not secret:
            raise RuntimeError("P6_OUTCOME_GATE: SPY SIP benchmark unavailable and no Alpaca credentials")
        bars,trace=history.gather_history(["SPY"],key,secret,now,
            lookback=750,group_size=1)
        spy=bars["SPY"]
        spy_calls=trace["requests"]
    if not spy:
        raise RuntimeError("P6_OUTCOME_GATE: no SPY SIP benchmark observations")
    rows=evaluate(events,by_id,spy,latest,protocol)
    summary=summarize(rows,days,protocol,latest)
    body={"schema_version":"1.0","protocol_id":protocol["protocol_id"],
          "asof_market_session":latest,
          "observed_at_utc":now.astimezone(dt.timezone.utc).isoformat(),
          "summary":summary,"candidate_outcomes":rows,
          "source_data_adjustment":"split",
          "spy_sip_requests":spy_calls,
          "orders_enabled":False,"alpha_verified":False}
    raw=seal.stable(body)
    sha=hashlib.sha256(raw).hexdigest()
    zipdata=gzip.compress(raw,mtime=0)
    dest=root/"forward_outcomes"/latest[:4]/latest[5:7]/latest[8:10]
    dest.mkdir(parents=True,exist_ok=True)
    file=dest/("outcome_"+latest+"_"+sha[:16]+".json.gz")
    if file.exists() and file.read_bytes()!=zipdata:
        raise ValueError("P6_OUTCOME_GATE: immutable daily outcome collision")
    file.write_bytes(zipdata)
    result={"status":"PROSPECTIVE_OUTCOMES_RESEARCH_ONLY",
        "asof_session":latest,"prospective_event_count":len(events),
        "observed_signal_sessions":len(days),
        "matured_20d_events":summary["primary_horizon_status_counts"].get(
            "MATURED_MATCHED_RESEARCH_ONLY",0),
        "censored_primary_events":sum(count for k,count in
            summary["primary_horizon_status_counts"].items() if k.startswith("CENSORED_")),
        "calendar_sessions_elapsed":summary["calendar_sessions_elapsed_since_registration"],
        "spy_sip_requests":spy_calls,
        "archive_path":str(file.relative_to(root)),
        "sha256":sha,"alpha_verified":False,"orders_enabled":False}
    (out/"phase6_maturity_audit.json").write_text(
        json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"phase6_maturity_summary.json").write_text(
        json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print("P6_FORWARD_MATURITY "+json.dumps(result,ensure_ascii=False),flush=True)
    return result

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("P6_FORWARD_MATURITY_FAILED "+type(exc).__name__+":"+str(exc),
              file=sys.stderr,flush=True)
        sys.exit(2)
