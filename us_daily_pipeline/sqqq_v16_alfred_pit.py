#!/usr/bin/env python3
"""SQQQ v1.6 ALFRED history: strict two-session-embargo vintage macro study.

Use actual FRED/ALFRED historical realtime intervals (not revised FRED charts).
Source-sensitive; no result if the API key, complete history, or vintage provenance
is unavailable. Reuses SOXS v1.9 weekly-asymmetric engine unchanged.
Never place trading orders or promote a champion.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sqqq_research import INPUT, read_verified, metric_summary
from sqqq_v12_weekly import full_week_endpoints, simulate
from sqqq_v14_leading_risk import risk_flags, make_schedule
from sqqq_v12_optimize import FOLDS, metrics

VERSION="SQQQ_v16_macro_alfred_two_session_embargo_v1"
SERIES=("VIXCLS","BAMLH0A0HYM2","DGS10")
SIGNALS=("VIX30","VIX_4W_UP5","HY_SPREAD_4W_UP0P35",
         "DGS10_4W_UP0P40","VIX_OR_HY","VIX_OR_HY_OR_RATES")
BASELINE_FAST="W02_08"
TARGET=.60
DEFENSE=.20
BORROW=5.
ENDPOINT="https://api.stlouisfed.org/fred/series/observations"
OBS_START="2015-06-01"
MAX_PAGES_PER_SERIES=12
PAGE_SIZE=10000
MAX_RESPONSE_BYTES=4_000_000


def scan_observation(raw,series):
    """Parse ALFRED realtime intervals; preserve all released historical versions."""
    if raw.get("output_type") not in (1,"1"):
        raise ValueError("FRED_OUTPUT_TYPE_NOT_REALTIME_INTERVALS")
    clean=[]
    for x in raw.get("observations",[]):
        try:
            o=dt.date.fromisoformat(x["date"])
            a=dt.date.fromisoformat(x["realtime_start"])
            b=dt.date.fromisoformat(x["realtime_end"])
        except (KeyError,TypeError) as err:
            raise ValueError("BAD_ALFRED_DATE_FIELDS") from None
        if a>b or x.get("value")=="":
            raise ValueError("BAD_ALFRED_REALTIME_RANGE")
        if x.get("value")==".":
            continue
        try:
            value=float(x["value"])
        except (TypeError,ValueError):
            raise ValueError("BAD_ALFRED_NUMERIC") from None
        if not math.isfinite(value):
            raise ValueError("NONFINITE_ALFRED_NUMERIC")
        if value<0 and series in ("VIXCLS","BAMLH0A0HYM2"):
            raise ValueError("NEGATIVE_VOL_OR_OAS")
        clean.append((o,a,b,value))
    if not clean:
        raise ValueError("NO_ALFRED_OBSERVATIONS")
    return clean


def official_versions(series,api_key,start,end,opener=urlopen):
    """Single historical period, paginated. No secrets in returned audit/errors."""
    if series not in SERIES or len(api_key)!=32 or not api_key.isalnum():
        raise ValueError("MISSING_OR_UNAPPROVED_FRED_KEY_OR_SERIES")
    if dt.date.fromisoformat(start)>dt.date.fromisoformat(end):
        raise ValueError("BAD_ALFRED_QUERY_RANGE")
    output=[];hashes=[];offset=0
    for page in range(MAX_PAGES_PER_SERIES):
        query={"api_key":api_key,"series_id":series,"file_type":"json",
               "observation_start":OBS_START,"observation_end":end,
               "realtime_start":start,"realtime_end":end,
               "output_type":"1","limit":str(PAGE_SIZE),"offset":str(offset)}
        url=ENDPOINT+"?"+urlencode(query)
        req=Request(url,headers={"User-Agent":"SQQQ-research-PIT-v1.6"})
        try:
            with opener(req,timeout=45) as fd:
                body=fd.read(MAX_RESPONSE_BYTES+1)
        except (HTTPError,URLError,TimeoutError):
            raise ValueError("ALFRED_NETWORK_OR_HTTP_BLOCKED") from None
        if len(body)>MAX_RESPONSE_BYTES:
            raise ValueError("ALFRED_RESPONSE_TOO_LARGE")
        hashes.append(hashlib.sha256(body).hexdigest())
        try:
            obj=json.loads(body)
        except (ValueError,UnicodeError):
            raise ValueError("ALFRED_INVALID_JSON") from None
        if (obj.get("realtime_start")!=start or obj.get("realtime_end")!=end or
            obj.get("output_type") not in (1,"1") or
            int(obj.get("offset",-1))!=offset):
            raise ValueError("ALFRED_REQUEST_RESPONSE_MISMATCH")
        rows=obj.get("observations")
        if not isinstance(rows,list):
            raise ValueError("ALFRED_MISSING_ROWS")
        output+=scan_observation(obj,series) if rows else []
        total=int(obj.get("count",-1))
        if total<0: raise ValueError("ALFRED_MISSING_TOTAL_COUNT")
        offset+=len(rows)
        if offset>=total:
            if offset!=total:
                raise ValueError("ALFRED_COUNT_MISMATCH")
            return output,{"series":series,"provider":"ALFRED_FRED_API",
                "output_type":1,"realtime_start":start,"realtime_end":end,
                "observation_start":OBS_START,"response_pages_sha256":hashes,
                "rows":len(output),"count":total,"version_rows_complete":True}
        if not rows:
            raise ValueError("ALFRED_EARLY_EMPTY_PAGE")
    raise ValueError("ALFRED_PAGINATION_LIMIT")


def latest_asof(rows,cutoff,maximum_age):
    """Selection uses (observation date, realtime interval), never final revision."""
    eligible={}
    for obs,start,end,value in rows:
        if obs>cutoff or not (start<=cutoff<=end):
            continue
        prior=eligible.get(obs)
        if prior is not None and (prior[0]!=start or abs(prior[1]-value)>1e-12):
            raise ValueError("AMBIGUOUS_REALTIME_VINTAGE:" + obs.isoformat())
        eligible[obs]=(start,value)
    if not eligible:
        return None
    observed=max(eligible)
    if (cutoff-observed).days>maximum_age:
        return None
    return {"date":observed.isoformat(),"value":eligible[observed][1],
            "real_time_start":eligible[observed][0].isoformat(),
            "vintage_cutoff":cutoff.isoformat(),
            "age_days":(cutoff-observed).days}


def change_28d(rows,cutoff,max_age):
    """Latest known value vs latest as-of >=28 calendar days earlier, same vintage."""
    latest=latest_asof(rows,cutoff,max_age)
    if latest is None:return None
    target=dt.date.fromisoformat(latest["date"])-dt.timedelta(days=28)
    # Compare BOTH points in the SAME historical ALFRED vintage. Older releases
    # must not be needlessly required to exist in a different earlier vintage.
    # This protects against mixing future revisions into an older observation.
    cutoff_eligible=[(obs,a,b,v) for obs,a,b,v in rows
                     if obs<=target and a<=cutoff<=b]
    if not cutoff_eligible:return None
    oldest=max(x[0] for x in cutoff_eligible)
    current=[x[3] for x in cutoff_eligible if x[0]==oldest]
    if len(current)!=1 or (target-oldest).days>max_age:
        return None
    return {"delta":latest["value"]-current[0],
            "latest":latest,"previous_date":oldest.isoformat(),
            "previous_value":current[0]}


def completed_week_features(bars,versions):
    """Historical weekly macro mask, two COMPLETE XNYS sessions release embargo."""
    week_indices=sorted(full_week_endpoints(bars))
    out={}
    for i in week_indices:
        date=bars[i]["date"].isoformat()
        vintage=bars[i-2]["date"]  # Source gate guarantees contiguous NYSE trading sessions.
        # Do not permit i-2 to be from a future/incomplete session.
        if i<199:
            out[date]={"status":"WARMUP","vintage_cutoff":vintage.isoformat()}
            continue
        if i<2 or vintage>=bars[i]["date"]:
            raise ValueError("BAD_MACRO_VINTAGE_EMBARGO")
        vix=latest_asof(versions["VIXCLS"],vintage,10)
        hy=latest_asof(versions["BAMLH0A0HYM2"],vintage,14)
        rate=latest_asof(versions["DGS10"],vintage,10)
        dv=change_28d(versions["VIXCLS"],vintage,10)
        dh=change_28d(versions["BAMLH0A0HYM2"],vintage,14)
        dr=change_28d(versions["DGS10"],vintage,10)
        if any(x is None for x in (vix,hy,rate,dv,dh,dr)):
            out[date]={"status":"BLOCKED_PIT_GAP",
                       "vintage_cutoff":vintage.isoformat()}
            continue
        flags={"VIX30":vix["value"]>=30,
               "VIX_4W_UP5":dv["delta"]>=5,
               "HY_SPREAD_4W_UP0P35":dh["delta"]>=.35,
               "DGS10_4W_UP0P40":dr["delta"]>=.40}
        flags["VIX_OR_HY"]=flags["VIX30"] or flags["VIX_4W_UP5"] or flags["HY_SPREAD_4W_UP0P35"]
        flags["VIX_OR_HY_OR_RATES"]=flags["VIX_OR_HY"] or flags["DGS10_4W_UP0P40"]
        out[date]={"status":"PIT_TWO_SESSION_PASS",
            "vintage_cutoff":vintage.isoformat(),
            "macro_flags":flags,"values":{"VIXCLS":vix,"BAMLH0A0HYM2":hy,
                                         "DGS10":rate},
            "delta4week":{"VIXCLS":dv["delta"],"BAMLH0A0HYM2":dh["delta"],
                          "DGS10":dr["delta"]}}
    return out


def overlay_prices(price_schedule,features,rule):
    if rule not in SIGNALS:raise ValueError("UNREGISTERED_MACRO_RULE")
    out={}
    for day,px in price_schedule.items():
        ft=features.get(day)
        if ft is None or (ft["status"] not in ("WARMUP","PIT_TWO_SESSION_PASS")):
            raise ValueError("BLOCK_MACRO_INCOMPLETE_PIT_HISTORY")
        macro=ft["status"]=="PIT_TWO_SESSION_PASS" and ft["macro_flags"][rule]
        out[day]={"cap":DEFENSE if macro or px["cap"] is not None else None,
            "label":rule+"_OR_QQQ" if macro else px.get("label","NONE"),
            "known_at_close":day,
            "macro_cutoff":ft["vintage_cutoff"],
            "macro_on":macro}
    return out


def score_one(bars,guard,source):
    path,acc,trades,weeks,exposure=simulate(
        bars,target=TARGET,borrow_pct=BORROW,guard_schedule=guard)
    return {"full":metric_summary(path),
        "account":acc,"guard_buybacks":acc["guard_reductions"],
        "folds":{name:{"train":metrics(path,train0,train1),
                       "test":metrics(path,test0,test1)}
                 for name,train0,train1,test0,test1 in FOLDS}}


def study(root,key,opener=urlopen):
    bars,source=read_verified(root,min_sessions=252)
    prices=risk_flags(bars,full_week_endpoints(bars))
    base=make_schedule(prices,"W02_08",DEFENSE,0)
    baseline=score_one(bars,base,source)
    if not key:
        return {"schema":VERSION,"status":"BLOCKED_NO_FRED_API_KEY",
            "price_baseline":baseline,
            "macros_in_backtest":False,
            "economic_performance_verified":False,
            "alpha_claim_allowed":False,"champion_promoted":False,
            "automatic_orders_enabled":False}
    cutoff=bars[-1]["date"].isoformat()
    start="2015-06-01"
    series,provenance={},{}
    for name in SERIES:
        series[name],provenance[name]=official_versions(
            name,key,start,cutoff,opener=opener)
    weekly=completed_week_features(bars,series)
    missing=[day for day,ft in weekly.items() if ft["status"]=="BLOCKED_PIT_GAP"]
    if missing:
        return {"schema":VERSION,"status":"BLOCKED_PIT_GAPS",
            "source":source,"baseline_price_only":baseline,
            "source_provenance":provenance,
            "missing_count":len(missing),"missing_examples":missing[:12],
            "macro_results_unavailable":True,
            "alpha_claim_allowed":False,"champion_promoted":False,
            "automatic_orders_enabled":False}
    results={}
    for name in SIGNALS:
        merged=overlay_prices(base,weekly,name)
        results[name]=score_one(bars,merged,source)
        results[name]["active_macro_weeks"]=sum(
            int(x["macro_on"]) for x in merged.values())
    return {"schema":VERSION,"status":"PASS_EXPLORATORY_PIT_HISTORY_NOT_BLIND",
        "source":source,"historical_alfred_provenance":provenance,
        "weekly_macro_coverage":{"weeks":len(weekly),
              "vintage_embargo_complete_nyse_sessions":2},
        "baseline":baseline,"macro_variants":results,
        "all_historical_samples_seen_before":True,
        "source_data_history_release_time_intraday_certified":False,
        "economic_performance_verified":False,
        "alpha_claim_allowed":False,"champion_promoted":False,
        "automatic_orders_enabled":False,
        "limitations":["Historical real-time intervals may not certify exact intraday FRED update time; two trading-day embargo.",
          "Data coverage gaps block every macro strategy; never substitute revised FRED charts.",
          "SQQQ cash distributions owed by short sellers excluded from price-only return.",
          "Real borrow availability/cost/margin and independent blinded OOS not verified."]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input-dir",type=Path,default=INPUT)
    opts=parser.parse_args()
    out=opts.input_dir/"sqqq_v16_alfred_pit_macro_research.json"
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=study(opts.input_dir,os.getenv("FRED_API_KEY","").strip())
        out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        print(json.dumps({"status":result["status"],"orders":False,
                          "champion":False},ensure_ascii=False),flush=True)
        # A BLOCKED macro history must FAIL the workflow: artifact is evidence,
        # not a false-green CI job claiming an ALFRED backtest was completed.
        if result["status"]!="PASS_EXPLORATORY_PIT_HISTORY_NOT_BLIND":
            raise SystemExit(3)
    except SystemExit:
        raise
    except Exception as exc:
        # NEVER stringify exceptions with signed request URLs / FRED API keys.
        audit={"schema":VERSION,"status":"BLOCKED_MACRO_SOURCE_ERROR",
               "reason_type":type(exc).__name__,
               "automatic_orders_enabled":False,"champion_promoted":False}
        out.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf8")
        print(json.dumps(audit),flush=True)
        raise SystemExit(2)


if __name__=="__main__":main()
