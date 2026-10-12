#!/usr/bin/env python3
"""Phase 4: append-only split-adjusted EOD refresh of archived mixed-asset shards.

Use the SAME frozen Alpaca 2026-10-12 current US-equity cohort, no stock/ETF/
crypto-related security split. Validate a recent overlap on every symbol with
Alpaca SIP adjustment=split. A changed overlap triggers a full 650-day rebase
for that symbol; raw bars are NEVER appended to split-adjusted series.

Existing 64 history shards are recovered and each accepted market day's delta
is content-addressed in history_updates/. No live orders; all research is
limited to acquired shards, never called 13,203-stock full-market research
until all shards genuinely have history to the same completed session.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import pathlib
import sys
from zoneinfo import ZoneInfo

import exchange_calendars as xc

import history_shard_batch as history
import history_shard_coverage as history_coverage
import research_screen_shard as screens
import daily_report
import supplemental_research
import prospective_oos

ROOT=pathlib.Path(__file__).resolve().parent
COLUMNS=("date","open","high","low","close","volume")
FROZEN_COHORT_DIGEST=None
MIN_BARS=220
MAX_PER_RUN=64

def latest_completed_session(now):
    if now.tzinfo is None:
        raise ValueError("INCREMENTAL_GATE: timezone-naive clock")
    ny=now.astimezone(ZoneInfo("America/New_York"))
    date=ny.date() if ny.time()>=dt.time(17,0) else ny.date()-dt.timedelta(days=1)
    cal=xc.get_calendar("XNYS")
    return cal.date_to_session(date.isoformat(),direction="previous").date().isoformat()

def bytes_pack(payload):
    raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode("utf-8")
    return gzip.compress(raw,mtime=0),hashlib.sha256(raw).hexdigest()

def bar_ok(row):
    if not isinstance(row,list) or len(row)!=6 or not isinstance(row[0],str):
        raise ValueError("INCREMENTAL_GATE: bad bar schema")
    dt.date.fromisoformat(row[0])
    o,h,l,c,v=row[1:]
    if not all(isinstance(x,(float,int)) and math.isfinite(x) for x in (o,h,l,c,v)):
        raise ValueError("INCREMENTAL_GATE: non-finite bar")
    if not (0<l<=min(o,c)<=max(o,c)<=h and v>=0):
        raise ValueError("INCREMENTAL_GATE: impossible bar")
    return True

def validated_rows(rows):
    last=""
    out=[]
    for row in rows:
        bar_ok(row)
        if row[0]<=last:
            raise ValueError("INCREMENTAL_GATE: unordered or repeated session")
        last=row[0]
        out.append(list(row))
    return out

def near_bar(a,b):
    if a[0]!=b[0]:
        return False
    return all(math.isclose(float(x),float(y),rel_tol=1e-7,abs_tol=1e-5)
               for x,y in zip(a[1:],b[1:]))

def load_bases(root=ROOT,max_shards=MAX_PER_RUN):
    frozen_assets,_,expected=history.load_frozen_cohort(root)
    allowed={}
    if frozen_assets:
        all_eligible,selected,_,actual=history.universe.prepare_universe(
            frozen_assets,0,1,0)
        if actual!=expected:
            raise ValueError("INCREMENTAL_GATE: frozen census reconstitution mismatch")
        for asset in all_eligible:
            ident=asset["asset_id"]
            shard=int(hashlib.sha256(ident.encode()).hexdigest()[:16],16)%64
            allowed[ident]=(asset["symbol"],shard)
    archives=sorted((root/"history_shards").glob("shard_*/history_*.json.gz"))
    best={}
    for file in archives:
        pack,sha=history_coverage.load(file)
        if pack.get("asset_universe_sha256")!=expected:
            # This does not join a different day's constituent snapshot.
            continue
        if pack.get("capped") or pack.get("shard_count")!=64:
            continue
        sid=pack["shard_id"]
        if file.parent.name!="shard_%03d"%sid:
            raise ValueError("INCREMENTAL_GATE: shard path identity")
        when=dt.datetime.fromisoformat(pack["observed_at_utc"].replace("Z","+00:00"))
        existing=best.get(sid)
        if existing is None or (when,sha)>(existing[0],existing[1]):
            best[sid]=(when,sha,file,pack)
    if len(best)>max_shards:
        raise ValueError("INCREMENTAL_GATE: excessive shard count")
    if not best:
        raise ValueError("INCREMENTAL_GATE: no frozen aligned baseline shards")
    ids={}
    state={}
    baseline_dates={}
    for sid,(_,sha,file,pack) in sorted(best.items()):
        if len(pack["selection"])!=pack["eligible_in_shard"]:
            raise ValueError("INCREMENTAL_GATE: incomplete cohort shard")
        symbols=set()
        for entry in pack["selection"]:
            symbol=entry["symbol"]
            identifier=entry["asset_id"]
            if symbol in symbols or identifier in ids:
                raise ValueError("INCREMENTAL_GATE: duplicate symbol or ID")
            if allowed and allowed.get(identifier)!=(symbol,sid):
                raise ValueError("INCREMENTAL_GATE: symbol/asset ID not in frozen shard")
            ids[identifier]=sid
            symbols.add(symbol)
        if symbols!=set(pack["data"]):
            raise ValueError("INCREMENTAL_GATE: selection bars mismatch")
        state[sid]={"selection":pack["selection"],"data":{
            sym:validated_rows(pack["data"][sym]) for sym in symbols},
            "base_sha256":sha,
            "baseline_observed_utc":pack["observed_at_utc"]}
        baseline_dates[sid]=pack["collection_trace"]["latest_complete_ny"]
    return state,baseline_dates,expected

def load_delta_archives(root,expected_cohort):
    paths=sorted((root/"history_updates").glob("*/*/*/market_*.json.gz"))
    model_sha=hashlib.sha256((root/"supplemental_research.py").read_bytes()).hexdigest()
    attest_file=root/"history_updates"/"legacy_observation_attestations_v1.json"
    attestations=(json.loads(attest_file.read_text(encoding="utf-8")).get("records",{})
                  if attest_file.exists() else {})
    data={}
    for path in paths:
        raw=gzip.decompress(path.read_bytes())
        sha=hashlib.sha256(raw).hexdigest()
        if not path.name.endswith("_"+sha[:16]+".json.gz"):
            raise ValueError("INCREMENTAL_GATE: delta SHA mismatch")
        x=json.loads(raw)
        if (x.get("schema_version")!="1.0" or
            x.get("cohort_sha256")!=expected_cohort or
            x.get("model_engine_sha256")!=model_sha or
            x.get("not_historical_pit_or_prospective_oos") is not True or
            x.get("orders_enabled") is not False):
            raise ValueError("INCREMENTAL_GATE: delta provenance mismatch")
        session=x.get("market_session")
        dt.date.fromisoformat(session)
        if not x.get("observed_at_utc"):
            # The first production SIP late-print archive was written before
            # the observer timestamp field existed. Keep its bytes immutable;
            # only accept an explicitly fingerprinted, externally evidenced
            # upper-bound observation timestamp from GitHub run evidence.
            att=attestations.get(sha)
            if not att or att.get("market_session")!=session:
                raise ValueError("INCREMENTAL_GATE: unattributed legacy delta observation time")
            x["observed_at_utc"]=att["observed_at_utc"]
            x["legacy_observation_attestation_sha256"]=sha
        observed=dt.datetime.fromisoformat(x["observed_at_utc"].replace("Z","+00:00"))
        if observed.tzinfo is None:
            raise ValueError("INCREMENTAL_GATE: naive observed delta clock")
        if session in data:
            raise ValueError("INCREMENTAL_GATE: competing updates for same session")
        if path.parent.parts[-3:]!=(session[:4],session[5:7],session[8:10]):
            raise ValueError("INCREMENTAL_GATE: archive session path mismatch")
        data[session]=x
    return data

def apply_change(rows,change,session):
    if not isinstance(change,dict):
        raise ValueError("INCREMENTAL_GATE: malformed delta change")
    appended=validated_rows(change.get("appended",[]))
    patched=validated_rows(change.get("patched",[]))
    replaced=change.get("rebased")
    if replaced is not None:
        if appended or patched:
            raise ValueError("INCREMENTAL_GATE: rebase cannot coexist with patch/append")
        rewritten=validated_rows(replaced)
        if rewritten and rewritten[-1][0]>session:
            raise ValueError("INCREMENTAL_GATE: rebase includes future")
        return rewritten
    last=rows[-1][0] if rows else ""
    if any(x[0]<=last or x[0]>session for x in appended):
        raise ValueError("INCREMENTAL_GATE: non-monotonic or future append")
    old_dates={x[0] for x in rows}
    if any(x[0] not in old_dates or x[0]>session for x in patched):
        raise ValueError("INCREMENTAL_GATE: patch cannot insert a date or see the future")
    fixes={x[0]:x for x in patched}
    result=[fixes.get(x[0],x) for x in rows]+appended
    return validated_rows(result)

def replay(state,baseline_dates,updates):
    for session,archive in sorted(updates.items()):
        for sid_text,group in archive["changes"].items():
            sid=int(sid_text)
            if sid not in state:
                continue
            if session<baseline_dates[sid]:
                # A newer baseline contains every prior-day session already.
                continue
            if session==baseline_dates[sid]:
                # Same-session SIP late prints (especially volume) can arrive
                # AFTER the full shard's earlier observed timestamp. Patches
                # are only replayed when the delta is genuinely newer.
                delta_time=archive.get("observed_at_utc")
                baseline_time=state[sid].get("baseline_observed_utc")
                if not delta_time or not baseline_time or delta_time<=baseline_time:
                    continue
            if set(group)-set(state[sid]["data"]):
                raise ValueError("INCREMENTAL_GATE: introduced alien symbol")
            for sym,change in group.items():
                state[sid]["data"][sym]=apply_change(state[sid]["data"][sym],change,session)
    return state

def check_overlap(existing,fresh,overlap_start,session):
    """Whether 650-day full rebase is necessary: any overlap revision or hole."""
    fresh=validated_rows(fresh)
    prior={row[0]:row for row in existing if overlap_start<=row[0]<=session}
    fetched={row[0]:row for row in fresh}
    # Existing overlap disappearing, late fills inside earlier history,
    # or split adjustment revision all require a complete history rebuild.
    if any(day not in fetched or not near_bar(bar,fetched[day])
           for day,bar in prior.items()):
        return True
    newest=existing[-1][0] if existing else ""
    if any(day<=newest and day not in prior for day in fetched):
        return True
    return False

def incremental_change_plan(existing,fresh,overlap_start,session):
    """Decide local price/volume correction vs genuine historical rebase.

    Split events change old adjusted PRICE levels over many sessions. Late SIP
    prints often revise VOLUME only (or very recent OHLCV). No historical
    price level is inferred. Older OHLC changes trigger authoritative full
    history refetch; never derive an implied split factor.
    """
    fresh=validated_rows(fresh)
    previous={x[0]:x for x in existing if overlap_start<=x[0]<=session}
    current={x[0]:x for x in fresh}
    latest=existing[-1][0] if existing else ""
    if any(d not in current for d in previous):
        return {"requires_full":True,"reason":"HISTORICAL_DATE_REMOVED"}
    if any(d<=latest and d not in previous for d in current):
        return {"requires_full":True,"reason":"LATE_DATE_INSERTED"}
    recent=set(x[0] for x in existing[-2:])
    patched=[]
    price_edits=0
    volume_edits=0
    for date in sorted(previous):
        before,after=previous[date],current[date]
        px_changed=any(not math.isclose(float(a),float(b),
                            rel_tol=1e-7,abs_tol=1e-5)
                       for a,b in zip(before[1:5],after[1:5]))
        vol_changed=not math.isclose(float(before[5]),float(after[5]),
                                     rel_tol=1e-7,abs_tol=1e-5)
        if px_changed and date not in recent:
            return {"requires_full":True,
                    "reason":"OLDER_SPLIT_ADJUSTED_PRICE_REVISION",
                    "first_price_revision_date":date}
        if px_changed or vol_changed:
            patched.append(after)
            price_edits+=int(px_changed)
            volume_edits+=int(vol_changed)
    appended=[x for x in fresh if x[0]>latest]
    return {"requires_full":False,"patched":patched,"appended":appended,
            "recent_price_edits":price_edits,"volume_edits":volume_edits,
            "reason":"LOCAL_SIP_LATE_BAR_PATCH" if patched else "APPEND_ONLY"}

def overlap_diagnostic(existing,fresh,overlap_start,session):
    """First observed overlap mismatch, public OHLCV facts only."""
    base={x[0]:x for x in existing if overlap_start<=x[0]<=session}
    current={x[0]:x for x in fresh}
    for date in sorted(base):
        if date not in current:
            return {"kind":"EXISTING_DATE_MISSING_IN_NEW_SIP_WINDOW","date":date,
                    "old_close":base[date][4],"new_close":None}
        if not near_bar(base[date],current[date]):
            a,b=base[date],current[date]
            return {"kind":"OVERLAP_PRICE_OR_VOLUME_REVISION","date":date,
                    "old_ohlcv":a[1:],"fresh_ohlcv":b[1:],
                    "close_ratio_old_to_fresh":round(a[4]/b[4],8) if b[4] else None}
    latest=existing[-1][0] if existing else ""
    for date in sorted(current):
        if date<=latest and date not in base:
            return {"kind":"LATE_HISTORICAL_DATE_INSERTED","date":date}
    return {"kind":"UNKNOWN_OVERLAP_MISMATCH"}

def refresh_shard(state,sid,session,now,key,secret,fetcher=history.universe.request_json,
                  window_days=65,full_refresh_fn=None,
                  rebase_limit=25,request_limit=1200):
    if window_days<30 or window_days>180:
        raise ValueError("INCREMENTAL_GATE: overlap window outside [30,180]")
    now_utc=now.astimezone(dt.timezone.utc)
    # Use raw latest complete session as the end-date guard; SIP is split adjusted.
    end=now_utc-dt.timedelta(minutes=30)
    from_date=dt.date.fromisoformat(session)-dt.timedelta(days=window_days)
    start=dt.datetime.combine(from_date,dt.time.min,tzinfo=dt.timezone.utc)
    symbols=sorted(state[sid]["data"])
    change={}
    full_rebases=[]
    call_count=0
    for group in history.batches(symbols,35):
        fetched,calls=history.historical_group(group,key,secret,start,end,
                                               dt.date.fromisoformat(session),
                                               fetcher=fetcher)
        call_count+=calls
        if call_count>request_limit:
            raise RuntimeError("INCREMENTAL_GATE: incremental API request limit reached")
        for symbol in group:
            previous=state[sid]["data"][symbol]
            current=[fetched[symbol][d] for d in sorted(fetched[symbol])]
            plan=incremental_change_plan(previous,current,from_date.isoformat(),session)
            needs_full=plan["requires_full"]
            if needs_full:
                diagnosis=overlap_diagnostic(previous,current,from_date.isoformat(),session)
                print("INCREMENTAL_OVERLAP_REVISION "+json.dumps({
                    "symbol":symbol,"shard_id":sid,**diagnosis},ensure_ascii=False),flush=True)
                if len(full_rebases)>=rebase_limit:
                    raise RuntimeError("INCREMENTAL_GATE: full-history revision budget exhausted")
                fn=full_refresh_fn or history.gather_history
                gathered,trace=fn([symbol],key,secret,now,
                                   lookback=690,group_size=1,fetcher=fetcher)
                if trace.get("adjustment","split")!="split" or trace.get("feed","sip")!="sip":
                    raise ValueError("INCREMENTAL_GATE: rebase must use split-adjusted SIP")
                call_count+=trace["requests"]
                if call_count>request_limit:
                    raise RuntimeError("INCREMENTAL_GATE: rebase exceeded API request limit")
                whole=validated_rows(gathered[symbol])
                if whole and whole[-1][0]>session:
                    raise ValueError("INCREMENTAL_GATE: rebase contains future day")
                # A historical correction must replace the full adjusted series.
                change[symbol]={"rebased":whole}
                full_rebases.append(symbol)
            else:
                if plan["patched"] or plan["appended"]:
                    change[symbol]={"patched":plan["patched"],
                                    "appended":plan["appended"]}
                    if plan["patched"]:
                        print("INCREMENTAL_LATE_SIP_BAR_PATCH "+json.dumps({
                            "symbol":symbol,"shard_id":sid,
                            "patched_count":len(plan["patched"]),
                            "price_edits":plan["recent_price_edits"],
                            "volume_edits":plan["volume_edits"]},ensure_ascii=False),
                            flush=True)
            if symbol in change:
                state[sid]["data"][symbol]=apply_change(previous,change[symbol],session)
    return change,{"shard_id":sid,"symbols":len(symbols),"changed_symbols":len(change),
        "patched_bar_count":sum(len(v.get("patched",[])) for v in change.values()),
        "full_history_rebases":full_rebases,"api_calls":call_count}

def research_on_current_session(state,session,root=ROOT):
    # The source, parameter model and engine remain exactly the precommitted
    # four Git blobs. Adding new assumptions requires a new versioned protocol.
    lock=daily_report.read_json(root/"prospective_oos_protocol_v1.json")
    prospective_oos.verify_lock(root,lock)
    registry=daily_report.read_json(root/"strategy_registry.json")
    source=daily_report.inspect_source(registry,root)
    if source["status"]!="PRIMARY_SOURCE_MAPPED":
        raise ValueError("INCREMENTAL_GATE: original source mapping lost")
    config=daily_report.read_json(root/"supplemental_assumptions_v1.json")
    if config.get("status")!="UNVALIDATED_NO_LIVE_ORDERS":
        raise ValueError("INCREMENTAL_GATE: model execution permission")
    raw_model=(root/"supplemental_research.py").read_bytes()
    model_sha=hashlib.sha256(raw_model).hexdigest()
    collected=[]
    excluded=[]
    per_strategy={x["id"]:0 for x in registry["strategies"]}
    alive=0
    for sid,record in sorted(state.items()):
        for asset in record["selection"]:
            sym=asset["symbol"]
            rows=record["data"][sym]
            # Histories >220 are allowed but must have a bar for CURRENT
            # complete market session; long inactive symbols fail closed.
            if len(rows)<MIN_BARS:
                excluded.append({"symbol":sym,"shard":sid,"reason":"INSUFFICIENT_BARS"})
                continue
            if rows[-1][0]!=session:
                excluded.append({"symbol":sym,"shard":sid,"reason":"NO_CURRENT_SESSION_BAR",
                                 "last_date":rows[-1][0]})
                continue
            alive+=1
            bars=[dict(zip(COLUMNS,x)) for x in rows]
            results=supplemental_research.evaluate_all(registry,bars,config)
            if len(results)!=10:
                raise ValueError("INCREMENTAL_GATE: missing ten decisions")
            for decision in results:
                if decision.get("orders_enabled") or decision.get("confirmed_trade_signal"):
                    raise ValueError("INCREMENTAL_GATE: unauthorized trade")
                if decision["research_candidate"]:
                    per_strategy[decision["strategy_id"]]+=1
                    collected.append({"symbol":sym,"asset_id":asset["asset_id"],
                        "shard_id":sid,"market_session":session,
                        "strategy_id":decision["strategy_id"],
                        "direction":decision["direction"],"status":decision["status"],
                        "missing_required_evidence":decision["missing_required_evidence"],
                        "evidence":decision["evidence"],
                        "research_candidate":True,"orders_enabled":False,
                        "confirmed_trade_signal":False,"historical_pit_unbiased":False,
                        "independent_oos":False})
    return collected,excluded,per_strategy,alive,model_sha

def run(root=ROOT,env=None,now=None,fetcher=history.universe.request_json):
    env=dict(os.environ if env is None else env)
    key=env.get("APCA_API_KEY_ID")
    secret=env.get("APCA_API_SECRET_KEY")
    if not key or not secret:
        raise RuntimeError("INCREMENTAL_MISSING_ALPACA_CREDENTIALS")
    now=now or dt.datetime.now(dt.timezone.utc)
    session=latest_completed_session(now)
    state,baselines,cohort_sha=load_bases(root)
    probe=env.get("US_INCREMENTAL_PROBE_ONLY","0")=="1"
    max_shards=int(env.get("US_INCREMENTAL_MAX_SHARDS","64"))
    if max_shards<1 or max_shards>64 or (max_shards<64 and not probe):
        raise ValueError("INCREMENTAL_GATE: partial shard mode requires explicit nonpersistent probe")
    if probe:
        keep=set(sorted(state)[:max_shards])
        state={sid:record for sid,record in state.items() if sid in keep}
        baselines={sid:value for sid,value in baselines.items() if sid in keep}
    prior=load_delta_archives(root,cohort_sha)
    replay(state,baselines,prior)
    if prior and session<max(prior):
        raise ValueError("INCREMENTAL_GATE: clock older than last sealed session")
    sealed=session in prior and not probe
    verify_existing=probe or env.get("US_INCREMENTAL_VERIFY_SAME_SESSION","0")=="1"
    report_rows=[]
    changes={}
    api_budget=int(env.get("US_INCREMENTAL_MAX_API_CALLS","1200"))
    rebase_budget=int(env.get("US_INCREMENTAL_MAX_FULL_REBASES","25"))
    if not 20<=api_budget<=10000 or not 0<=rebase_budget<=500:
        raise ValueError("INCREMENTAL_GATE: invalid API/rebase safety budget")
    if not sealed:
        for sid in sorted(state):
            if baselines[sid]>session:
                raise ValueError("INCREMENTAL_GATE: future-dated historical shard")
            # Normally an already-current base does not need an append; one-off
            # acceptance may explicitly revalidate the split-adjusted overlap.
            if baselines[sid]==session and not verify_existing:
                continue
            used_requests=sum(x["api_calls"] for x in report_rows)
            used_rebases=sum(len(x["full_history_rebases"]) for x in report_rows)
            shard_change,audit=refresh_shard(
                state,sid,session,now,key,secret,fetcher=fetcher,
                window_days=int(env.get("US_INCREMENTAL_LOOKBACK_DAYS","65")),
                rebase_limit=rebase_budget-used_rebases,
                request_limit=api_budget-used_requests)
            changes[str(sid)]=shard_change
            report_rows.append(audit)
            running_calls=sum(x["api_calls"] for x in report_rows)
            running_rebases=sum(len(x["full_history_rebases"]) for x in report_rows)
            if running_calls>api_budget or running_rebases>rebase_budget:
                raise RuntimeError("INCREMENTAL_GATE: data revision wave or API cost over budget")
            print("INCREMENTAL_SHARD "+json.dumps(audit,ensure_ascii=False),flush=True)
    candidates,excluded,per_strategy,screened,model_sha=research_on_current_session(
        state,session,root=root)
    included=sum(len(x["selection"]) for x in state.values())
    total_requests=sum(x["api_calls"] for x in report_rows)
    total_rebases=sum(len(x["full_history_rebases"]) for x in report_rows)
    if total_requests>api_budget or total_rebases>rebase_budget:
        raise RuntimeError("INCREMENTAL_GATE: data revision wave or API cost over budget")
    if included>0 and screened<max(1,int(included*0.30)):
        raise RuntimeError("INCREMENTAL_GATE: too few complete-session bars, possible SIP outage")
    if screened+len(excluded)!=included:
        raise ValueError("INCREMENTAL_GATE: asset coverage mismatch")
    if len({x["asset_id"] for x in candidates})>included:
        raise ValueError("INCREMENTAL_GATE: candidate count identity mismatch")
    record={
        "status":"PASS_PROBE_ONLY" if probe else (
            "ALREADY_SEALED" if sealed else "PASS_PARTIAL_MIXED_COHORT_DAILY_REFRESH"),
        "market_session":session,"cohort_sha256":cohort_sha,
        "observed_shards":sorted(state),"observed_shard_count":len(state),
        "expected_shards":64,"complete_asset_universe":not probe and len(state)==64 and included==13203,
        "probe_only":probe,
        "selected_assets":included,"current_session_screened_assets":screened,
        "excluded_assets":len(excluded),
        "research_candidate_count":len(candidates),
        "per_strategy":per_strategy,
        "revised_symbols_total":total_rebases,
        "late_sip_patched_bars":sum(x["patched_bar_count"] for x in report_rows),
        "request_count":total_requests,
        "source_bar_adjustment":"split","model_engine_sha256":model_sha,
        "original_universe_is_historical_PIT":False,
        "registered_independent_oos":False,"orders_enabled":False}
    out=root/"output"/"incremental"
    out.mkdir(parents=True,exist_ok=True)
    (out/"mixed_daily_audit.json").write_text(
        json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"mixed_daily_candidates.json").write_text(
        json.dumps(candidates,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"mixed_daily_exclusions.json").write_text(
        json.dumps(excluded,ensure_ascii=False,indent=2),encoding="utf-8")
    if not sealed and not probe:
        delta={"schema_version":"1.0","market_session":session,
            "observed_at_utc":now.astimezone(dt.timezone.utc).isoformat(),
            "cohort_sha256":cohort_sha,"model_engine_sha256":model_sha,
            "baseline_reference":"frozen_2026_10_12",
            "changes":changes,"per_shard_audit":report_rows,
            "research_candidate_count":len(candidates),
            "screened_asset_count":screened,
            "orders_enabled":False,
            "not_historical_pit_or_prospective_oos":True}
        data,sha=bytes_pack(delta)
        base=root/"history_updates"/session[:4]/session[5:7]/session[8:10]
        path=base/("market_"+session+"_"+sha[:16]+".json.gz")
        base.mkdir(parents=True,exist_ok=True)
        if path.exists() and path.read_bytes()!=data:
            raise ValueError("INCREMENTAL_GATE: immutable daily collision")
        path.write_bytes(data)
        record["durable_delta_archive"]=str(path.relative_to(root))
        record["durable_delta_sha256"]=sha
        (out/"mixed_daily_audit.json").write_text(
            json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    names={x["id"]:x["name"] for x in daily_report.read_json(root/"strategy_registry.json")["strategies"]}
    md=["# 十大策略｜混合资产池每日增量研究 v4.0","",
        "**从未分拆资产类型；所有候选仅供研究，禁止自动交易。**","",
        "- 美东完整交易日："+session,
        "- 冻结资产目录：2026-10-12实测13,203条初筛资产",
        "- 已建历史分片："+str(len(state))+"/64",
        "- 本轮有历史的资产："+str(included),
        "- 今日有日K并通过≥220日历史门禁："+str(screened),
        "- 今日研究候选："+str(len(candidates)),
        "- 全历史复权修订回补："+str(record["revised_symbols_total"])+"条",
        "- SIP请求数："+str(record["request_count"]),
        "- 全市场历史完整：**"+("是" if len(state)==64 else "否")+"**；前瞻OOS达标：否。","",
        "| 策略 | 候选数 |","|---|---:|"]
    for sid,count in per_strategy.items():
        md.append("| "+names[sid]+" | "+str(count)+" |")
    md+=["","## 数据口径与安全边界","",
        "- 每日对原有拆股调整历史进行65个自然日重叠核验，不把原始未复权日K直接拼接。",
        "- 发现重叠历史价量修订时，整只资产重新抓取完整拆股调整历史，再生成当日记录。",
        "- 历史分片尚未收全或日K缺失时，明确报告覆盖空缺，不能称全市场今日机会。",
        "- 冻结的是2026-10-12观察资产池，并非历史退市成分股无偏库；此前研究不等于独立样本外。",
        "- 严格不发出交易单、不计算臆造胜率。",""]
    (out/"mixed_daily_report.md").write_text("\n".join(md),encoding="utf-8")
    print("US_INCREMENTAL_DAILY "+json.dumps({k:record[k] for k in (
        "status","market_session","observed_shard_count","selected_assets",
        "current_session_screened_assets","research_candidate_count",
        "revised_symbols_total","request_count","orders_enabled")},ensure_ascii=False),flush=True)
    return record

if __name__=="__main__":
    try:run()
    except Exception as exc:
        print("US_INCREMENTAL_FAILED "+type(exc).__name__+":"+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)
