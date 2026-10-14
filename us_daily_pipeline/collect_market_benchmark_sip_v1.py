#!/usr/bin/env python3
"""Collect time-matched Alpaca SIP split-adjusted SPY and QQQ benchmarks.

Only observed historical EOD bars. QQQ tracks Nasdaq-100, not Nasdaq
Composite. Research performance uses identical strategy / index entry,
exit and 15bp-per-side costs, so no index return is invented or forward filled.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import sys

import history_shard_batch as history
import threshold_walkforward_v1 as wf

ROOT=pathlib.Path(__file__).resolve().parent
VERSION="alpaca_spy_qqq_historical_matched_sip_v1.0"

def collect(root=ROOT,env=None,fetch_fn=None):
    env=env or os.environ
    key=env.get("APCA_API_KEY_ID")
    secret=env.get("APCA_API_SECRET_KEY")
    folder=root/"output"/"threshold_study"
    study=json.loads((folder/"threshold_walkforward.json").read_text(encoding="utf-8"))
    if (study.get("status")!="PASS_PURGED_CHRONOLOGICAL_PRICE_ADV_RESEARCH" or
        study.get("input_shards")!=64 or
        study.get("orders_enabled") is not False):
        raise ValueError("INDEX_BARS_GATE: unverified original strategy research")
    session=dt.date.fromisoformat(study["market_session"])
    pairs=wf.date_pairs(session.isoformat())
    # Date-anchored download, NEVER based on runner wall-clock session which
    # may be days/months after the source study. Alpaca still retrieves actual
    # previously observed bars, but NO more recent events are used.
    asof=dt.datetime.combine(session+dt.timedelta(days=1),dt.time(8,0),
        tzinfo=dt.timezone.utc)
    observed=history.completed_ny(asof)
    if observed!=session:
        # Calendar mapping may differ on market holiday; require source
        # exactly the completed session, not the next or a previous date.
        raise ValueError("INDEX_BARS_GATE: wrong NYSE session completion cutoff")
    observations=None
    if fetch_fn is None:
        # Prefer the SAME independently archived SIP 64-shard cohort used by
        # original historical strategy signals (no vendor/split basis drift).
        # Original frozen 2026-10-12 baseline belongs to precisely this study.
        import history_daily_incremental as inc
        state,baselines,digest=inc.load_bases(root)
        if len(state)!=64 or digest!=study["cohort_sha256"]:
            raise ValueError("INDEX_BARS_GATE: frozen cohort source mismatch")
        inc.replay(state,baselines,inc.load_delta_archives(root,digest))
        archived={}
        for shard in state.values():
            for name in ("SPY","QQQ"):
                if name in shard["data"]:
                    if name in archived:
                        raise ValueError("INDEX_BARS_GATE: duplicated benchmark across shards")
                    archived[name]=shard["data"][name]
        if set(archived)=={"SPY","QQQ"}:
            observations={symbol:[row for row in archived[symbol]
                                  if row[0]<=session.isoformat()]
                          for symbol in ("SPY","QQQ")}
            trace={"requests":0,"calendar_windows":0,
                   "batch_groups":0,"latest_complete_ny":session.isoformat(),
                   "lookback_days":750,"adjustment":"split",
                   "feed":"sip","timeframe":"1Day",
                   "collection":"SAME_FROZEN_ALPACA_SIP_STUDY_SHARDS"}
            print("INDEX_BARS_REUSE_FROZEN_SOURCE",len(observations["SPY"]),
                  len(observations["QQQ"]),flush=True)
    if observations is None:
        if not key or not secret:
            raise ValueError("INDEX_BARS_GATE: no archived SPY/QQQ and Alpaca credentials missing")
        if fetch_fn is None:fetch_fn=history.gather_history
        observations,trace=fetch_fn(["SPY","QQQ"],key,secret,asof,
                                   lookback=750,group_size=2)
    if (trace.get("feed")!="sip" or trace.get("adjustment")!="split" or
        trace.get("timeframe")!="1Day" or
        trace.get("latest_complete_ny")!=session.isoformat()):
        raise ValueError("INDEX_BARS_GATE: wrong Alpaca historical feed or date")
    events=set()
    for p in pairs:events.update((p["required"][0],p["exit"]))
    for symbol in ("SPY","QQQ"):
        rows=observations.get(symbol)
        if not isinstance(rows,list) or len(rows)<65:
            raise ValueError("INDEX_BARS_GATE: missing "+symbol+" history")
        dates={x[0] for x in rows}
        if session.isoformat() not in dates or not events.issubset(dates):
            raise ValueError("INDEX_BARS_GATE: missing required exact benchmark sessions "+symbol)
        if any(x[0]>session.isoformat() for x in rows):
            raise ValueError("INDEX_BARS_GATE: future market bars in benchmark data")
    data={
       "version":VERSION,"market_session":session.isoformat(),
       "provider":"alpaca","feed":"sip","adjustment":"split",
       "timeframe":"1Day","scope":"NYSE_COMPLETED_HISTORICAL_SESSIONS",
       "requested_symbols":["SPY","QQQ"],
       "benchmark_meanings":{
          "SPY":"S&P500 ETF proxy, not cash total return index",
          "QQQ":"Nasdaq100 ETF proxy, NOT Nasdaq Composite"},
       "retrieved_at_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
       "query_cutoff_utc":asof.isoformat(),
       "observed_history_trace":trace,
       "source_60_mature_sessions":True,
       "orders_enabled":False,"alpha_verified":False,
       "bars":observations}
    encoded=json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    (folder/"sp500_nasdaq100_sip_benchmarks.json").write_bytes(encoded)
    print("US_MARKET_BENCHMARK_BARS "+json.dumps({
        "market_session":session.isoformat(),"SPY":len(observations["SPY"]),
        "QQQ":len(observations["QQQ"]),
        "request_count":trace.get("requests"),
        "sha256":hashlib.sha256(encoded).hexdigest(),"status":"PASS"}),flush=True)
    return data

if __name__=="__main__":collect()
