#!/usr/bin/env python3
"""SOXS v12.8 preregistered Chicago Fed financial conditions ALFRED collector.

Read-only: old-vintage NFCI, ANFCI and NFCICREDIT, plus original frozen SOXX
relative-weakness for downstream testing. No trading or data revisions allowed.
"""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, math, os, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import soxs_v126_continuous_backfill as prev
import soxs_v125_crisis_backfill as crisis

FIRST = dt.date(2016, 2, 17)
LAST = dt.date(2026, 7, 7)
SERIES = ("NFCI", "ANFCI", "NFCICREDIT")
THRESHOLDS = {"NFCI_4W_TIGHTEN": .15, "ANFCI_4W_TIGHTEN": .20,
              "CREDIT_4W_TIGHTEN": .15, "CREDIT_EARLY_SEMI_DIVERGENCE": .10}
ROOT = Path("us_daily_pipeline/output/soxs/v128")
OUT = ROOT/"year_audit.json"
RAW_DIR = ROOT/"official_alfred_raw"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def official_historical_request(series, vintage, key):
    if series not in SERIES: raise ValueError("SERIES_NOT_FROZEN")
    cut=dt.date.fromisoformat(vintage)
    start=(cut-dt.timedelta(days=100)).isoformat()
    params={"series_id":series,"api_key":key,"file_type":"json",
            "realtime_start":vintage,"realtime_end":vintage,
            "observation_start":start,"observation_end":vintage}
    url="https://api.stlouisfed.org/fred/series/observations?"+urlencode(params)
    for tries in range(3):
        try:
            with urlopen(Request(url,headers={"User-Agent":"SOXS-v12.8-historical-research"}),
                         timeout=35) as r:
                raw=r.read(3000001)
            if len(raw)>3000000:raise ValueError("API_RESPONSE_TOO_LARGE")
            obj=json.loads(raw)
            if "error_code" in obj:
                return None,None,{"status":"API_ERROR","code":obj["error_code"]}
            return obj,raw,None
        except HTTPError as exc:
            if tries<2 and exc.code in (429,500,502,503,504):
                time.sleep(2**tries+1);continue
            return None,None,{"status":"HTTP_ERROR","http_status":exc.code}
        except (URLError,TimeoutError) as exc:
            if tries<2:time.sleep(2**tries+1);continue
            return None,None,{"status":"NETWORK_ERROR","error_type":type(exc).__name__}
        except Exception as exc:
            return None,None,{"status":"REQUEST_ERROR","error_type":type(exc).__name__}
    raise AssertionError("UNREACHABLE")

def snapshot_delta(payload, vintage):
    """Validate exact historical revision dates and exactly-4-week observation delta.

    A weekly observation is dated its Friday week-ending date; vintage may be
    following Wed, so Friday signal uses 2-full-NYSE-session conservative cut.
    """
    if not isinstance(payload,dict) or payload.get("realtime_start")!=vintage or payload.get("realtime_end")!=vintage:
        raise ValueError("WRONG_HISTORIC_VINTAGE")
    rows=payload.get("observations")
    if not isinstance(rows,list):raise ValueError("BAD_OBSERVATIONS_SCHEMA")
    asof=dt.date.fromisoformat(vintage)
    values={}
    for r in rows:
        d=dt.date.fromisoformat(r["date"])
        a=dt.date.fromisoformat(r["realtime_start"])
        b=dt.date.fromisoformat(r["realtime_end"])
        if d>asof or a>asof or b<asof:raise ValueError("FUTURE_OR_REVISED_VALUE")
        if d in values:raise ValueError("DUPLICATE_OBSERVATION")
        val=r.get("value")
        if val in (".",None):continue
        x=float(val)
        if not math.isfinite(x) or abs(x)>100:raise ValueError("INVALID_FINANCIAL_INDEX")
        values[d]=x
    if not values:return {"status":"NO_VINTAGE_VALUES"}
    last=max(values)
    if (asof-last).days>14:return {"status":"STALE_INDEX","last_observation":last.isoformat()}
    if (asof-last).days<0:raise ValueError("FUTURE")
    earlier=last-dt.timedelta(days=28)
    if earlier not in values:
        return {"status":"MISSING_EXACT_4W_HISTORY","last_observation":last.isoformat(),
                "expected_4w_observation":earlier.isoformat()}
    return {"status":"EXACT_DATE_VINTAGE_PASS","last_observation":last.isoformat(),
            "prior_observation":earlier.isoformat(),"last_value":values[last],
            "prior_value":values[earlier],"delta4":values[last]-values[earlier],
            "observation_age_calendar_days":(asof-last).days}

def select_signals(year):
    return prev.continuous_weekly(year)

def run(year,delay):
    key=os.environ.get("FRED_API_KEY","").strip()
    signals=select_signals(year)
    out={"schema":"SOXS_v128_contiguous_financial_conditions_ALFRED_v1",
         "year":year,"created_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
         "frozen_plan":"us_daily_pipeline/SOXS_V128_PRE_REGISTERED.md",
         "series":list(SERIES),"thresholds":THRESHOLDS,
         "historical_research_not_independent_oos":True,
         "intraday_release_timestamp_proven":False,
         "full_L3_completed":False,"trade_orders_enabled":False,
         "promote":"KEEP_V1_9",
         "embargo_nyse_complete_sessions":2,
         "rows":[],"summary":{}}
    if not key:
        out["status"]="BLOCKED_NO_FRED_API_KEY"
    else:
        RAW_DIR.mkdir(parents=True,exist_ok=True)
        for k, signal in enumerate(signals):
            vintage=crisis.vintage_cutoff(signal)
            rec={"signal_date":signal,"vintage":vintage,
                 "factors":{}}
            for sid in SERIES:
                time.sleep(delay)
                obj,raw,err=official_historical_request(sid,vintage,key)
                if err is not None:
                    rec["factors"][sid]=err;continue
                digest=sha(raw)
                name=sid+"__"+vintage+".json"
                path=RAW_DIR/name
                if path.exists() and sha(path.read_bytes())!=digest:
                    rec["factors"][sid]={"status":"OFFICIAL_RESPONSE_CHANGED"}
                    continue
                if not path.exists():path.write_bytes(raw)
                try:
                    parsed=snapshot_delta(obj,vintage)
                    parsed.update({"response_sha256":digest,"file":name})
                    rec["factors"][sid]=parsed
                except Exception as exc:
                    rec["factors"][sid]={"status":"INVALID_OFFICIAL_RESPONSE",
                                        "error_type":type(exc).__name__}
            out["rows"].append(rec)
            if (k+1)%13==0:
                print(json.dumps({"year":year,"completed":k+1,"total":len(signals)}),flush=True)
        summary={"signal_weeks":len(signals),
                 "factor_requests":len(signals)*len(SERIES),
                 "all3_complete":sum(all(row["factors"].get(s,{}).get("status")=="EXACT_DATE_VINTAGE_PASS"
                                      for s in SERIES) for row in out["rows"])}
        summary["factor_qualified"]={s:sum(row["factors"].get(s,{}).get("status")=="EXACT_DATE_VINTAGE_PASS"
                                             for row in out["rows"]) for s in SERIES}
        summary["factor_nonzero_tightening"]={
            s:sum(row["factors"].get(s,{}).get("status")=="EXACT_DATE_VINTAGE_PASS"
                  and row["factors"][s]["delta4"]>=t for row in out["rows"])
            for s,t in [("NFCI",.15),("ANFCI",.20),("NFCICREDIT",.15)]}
        out["summary"]=summary
        out["status"]="DATE_VINTAGE_DIAGNOSTIC" if summary["all3_complete"] else "PARTIAL_OFFICIAL_COVERAGE"
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"year":year,"status":out["status"],"summary":out["summary"]}),flush=True)
    return out

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--year",type=int,required=True)
    parser.add_argument("--delay-seconds",type=float,default=.5)
    args=parser.parse_args()
    if args.year not in range(2016,2027):parser.error("OUTSIDE_FROZEN_HISTORY")
    if not .5<=args.delay_seconds<=4:parser.error("UNSAFE_RATE")
    data=run(args.year,args.delay_seconds)
    if not any(v for v in data["summary"].get("factor_qualified",{}).values()):
        raise SystemExit(2)
