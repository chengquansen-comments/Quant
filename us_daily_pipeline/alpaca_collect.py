#!/usr/bin/env python3
"""Alpaca SIP daily-bar collector; fail closed; no credential persistence."""
import os,json,csv,datetime as dt,time,pathlib,urllib.parse,urllib.request,urllib.error
from zoneinfo import ZoneInfo
ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/os.getenv("US_OUTPUT_DIR","output")
SYMBOLS=[x.strip().upper() for x in os.getenv("US_SYMBOLS","SPY,QQQ,IWM,SMH,IGV,NVDA,MSFT,AAPL,AMZN,META,GOOGL,AVGO,TSLA,MU,TSM,ESTC,GCT,XOM").split(",") if x.strip()]
def diagnose(key,secret):
    """Probe old historical SIP and IEX; never silently substitute IEX."""
    probes={}
    for feed in ("sip","iex"):
        params={"symbols":"AAPL","timeframe":"1Day","start":"2025-09-02","end":"2025-09-10","feed":feed,"limit":"10"}
        url="https://data.alpaca.markets/v2/stocks/bars?"+urllib.parse.urlencode(params)
        req=urllib.request.Request(url,headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
        try:
            with urllib.request.urlopen(req,timeout=20) as resp:
                data=json.load(resp)
            probes[feed]={"http":200,"bars":len(data.get("bars",{}).get("AAPL",[]))}
        except urllib.error.HTTPError as e:
            raw=e.read(1024).decode("utf-8","replace")
            try:
                detail=json.loads(raw)
                msg=str(detail.get("message",""))[:300]
            except (ValueError,AttributeError):
                msg="unparseable response"
            probes[feed]={"http":e.code,"message":msg}
        except Exception as e:
            probes[feed]={"error":type(e).__name__}
    return probes

def collect():
    key=os.getenv("APCA_API_KEY_ID");secret=os.getenv("APCA_API_SECRET_KEY")
    if not key or not secret:raise RuntimeError("MISSING_ALPACA_CREDENTIALS: set GitHub Actions secrets")
    now_ny=dt.datetime.now(ZoneInfo("America/New_York"))
    today=now_ny.date()
    # Current NY trading day is included only after a conservative 17:00 ET EOD cutoff.
    latest_complete=today if now_ny.time()>=dt.time(17,0) else today-dt.timedelta(days=1)
    start=os.getenv("US_START_DATE") or (today-dt.timedelta(days=650)).isoformat()
    if dt.date.fromisoformat(start)>today:raise ValueError("INVALID_US_START_DATE")
    min_bars=int(os.getenv("US_MIN_BARS","220"))
    if min_bars<2:raise ValueError("INVALID_US_MIN_BARS")
    # SIP free-tier requests must end strictly before the last 15 minutes.
    # Use a conservative 30-minute lag in UTC; date-only 'today' can be
    # interpreted as a future cutoff and cause Alpaca HTTP 403.
    end=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=30)).isoformat().replace("+00:00","Z")
    probes=diagnose(key,secret)
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/"alpaca_permission_probe.json").write_text(json.dumps(probes,ensure_ascii=False,indent=2))
    print("ALPACA_PERMISSION_PROBE "+json.dumps(probes,ensure_ascii=False))
    if probes["sip"].get("http")!=200:
        raise RuntimeError("HISTORICAL_SIP_PROBE_FAILED; see alpaca_permission_probe.json")
    # Optional SOXS-only incremental path. Other US market workflows retain full collection.
    incremental=os.getenv("US_INCREMENTAL","0")=="1"
    cache=None
    cache_module=None
    start_date=dt.date.fromisoformat(start)
    if incremental:
        import soxs_incremental as cache_module
        try:
            cache=cache_module.load_verified_cache(OUT,SYMBOLS,start_date,latest_complete)
        except (ValueError,KeyError,TypeError,UnicodeError,OSError) as exc:
            print(f"ALPACA_CACHE_REJECTED_FULL_BACKFILL error={type(exc).__name__} reason={str(exc)[:160]}",flush=True)
            cache=None
        if cache is not None and cache["last"]==cache["expected_last"]:
            print(f"ALPACA_INCREMENTAL_UP_TO_DATE last={cache['last']} source=Alpaca_SIP",flush=True)
            return
    # Bounded requests: one symbol per request, at most 30 calendar days.
    # Preserve SIP as the sole production feed and paginate every window.
    result={symbol:[] for symbol in SYMBOLS}
    pages=0
    windows=0
    cursor=max(start_date,cache["last"]-dt.timedelta(days=45)) if cache is not None else start_date
    fetch_from=cursor
    print(f"ALPACA_COLLECTION_MODE {'INCREMENTAL' if cache is not None else 'FULL'} from={cursor}",flush=True)
    end_date=dt.datetime.fromisoformat(end.replace("Z","+00:00")).date()
    while cursor<=end_date:
        stop=min(cursor+dt.timedelta(days=29),end_date)
        # The last window uses the lagged timestamp; earlier windows end
        # at midnight UTC on the day following the inclusive window.
        stop_utc=(dt.datetime.combine(stop+dt.timedelta(days=1),dt.time.min,tzinfo=dt.timezone.utc))
        cutoff=min(stop_utc,dt.datetime.fromisoformat(end.replace("Z","+00:00")))
        for symbol in SYMBOLS:
            token=None
            page_count=0
            while True:
                params={"symbols":symbol,"timeframe":"1Day",
                        "start":dt.datetime.combine(cursor,dt.time.min,tzinfo=dt.timezone.utc).isoformat().replace("+00:00","Z"),
                        "end":cutoff.isoformat().replace("+00:00","Z"),
                        "feed":"sip","adjustment":"split","limit":"1000"}
                if token:params["page_token"]=token
                url="https://data.alpaca.markets/v2/stocks/bars?"+urllib.parse.urlencode(params)
                request=urllib.request.Request(url,headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
                for attempt in range(5):
                    try:
                        with urllib.request.urlopen(request,timeout=45) as response:body=json.load(response)
                        break
                    except urllib.error.HTTPError as e:
                        raw=e.read(2048).decode("utf-8","replace")
                        try:detail=str(json.loads(raw).get("message","unknown"))[:300]
                        except (ValueError,AttributeError):detail="unknown"
                        if e.code in (401,403):
                            raise RuntimeError(f"ALPACA_SIP_HTTP_{e.code} symbol={symbol} window={cursor}:{stop} message={detail}") from None
                        if e.code not in (429,500,502,503,504) or attempt==4:
                            raise RuntimeError(f"ALPACA_HTTP_{e.code} symbol={symbol} window={cursor}:{stop} message={detail}") from None
                        print(f"ALPACA_HTTP_RETRY symbol={symbol} window={cursor}:{stop} http={e.code} attempt={attempt+1}/5",flush=True)
                        time.sleep(min(2**attempt,8))
                    except (urllib.error.URLError,TimeoutError,OSError) as e:
                        # Windows/Anaconda can fail inside TLS do_handshake with
                        # FileNotFoundError. This is transport failure, not a SIP
                        # permission failure. Retry a fresh connection; fail closed.
                        reason=getattr(e,"reason",e)
                        kind=type(reason).__name__
                        if attempt==4:
                            raise RuntimeError(f"ALPACA_NETWORK_RETRIES_EXHAUSTED symbol={symbol} window={cursor}:{stop} error={kind}") from e
                        print(f"ALPACA_NETWORK_RETRY symbol={symbol} window={cursor}:{stop} error={kind} attempt={attempt+1}/5",flush=True)
                        time.sleep(min(2**attempt,8))
                result[symbol].extend(body.get("bars",{}).get(symbol,[]))
                pages+=1
                page_count+=1
                token=body.get("next_page_token")
                if not token:break
                if page_count>100:raise RuntimeError(f"PAGINATION_GUARD symbol={symbol} window={cursor}:{stop}")
        windows+=1
        print(f"ALPACA_WINDOW_DONE {cursor} {stop} symbols={len(SYMBOLS)} pages={pages}",flush=True)
        cursor=stop+dt.timedelta(days=1)
    OUT.mkdir(exist_ok=True,parents=True)
    report={"provider":"alpaca","feed":"sip","adjustment":"split","generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"status":"FAIL","pages":pages,"windows":windows,"latest_complete_ny":latest_complete.isoformat(),"symbols":[],"failures":[],"collection_mode":"INCREMENTAL" if cache is not None else "FULL","fetch_from":fetch_from.isoformat(),"previous_last":cache["last"].isoformat() if cache is not None else None}
    prepared={}
    for symbol,rows in result.items():
        try:
            clean={}
            for x in rows:
                date=dt.datetime.fromisoformat(x["t"].replace("Z","+00:00")).astimezone(ZoneInfo("America/New_York")).date()
                if date>latest_complete:continue
                if not (0<x["l"]<=min(x["o"],x["c"])<=max(x["o"],x["c"])<=x["h"] and x["v"]>=0):raise ValueError("INVALID_OHLCV")
                clean[date.isoformat()]=[date.isoformat(),x["o"],x["h"],x["l"],x["c"],x["v"]]
            if cache is not None:
                clean=cache_module.merge_incremental(cache["rows"][symbol],clean,fetch_from,cache["expected_last"])
            values=[clean[k] for k in sorted(clean)]
            if len(values)<min_bars:raise ValueError("INSUFFICIENT_BARS_"+str(len(values)))
            if (today-dt.date.fromisoformat(values[-1][0])).days>7:raise ValueError("STALE_LAST_BAR")
            prepared[symbol]=values
            last=values[-1];prior20=max(x[2] for x in values[-21:-1]);prior55=max(x[2] for x in values[-56:-1])
            avg50=sum(x[5] for x in values[-51:-1])/50
            report["symbols"].append({"symbol":symbol,"date":last[0],"bars":len(values),"close":last[4],"volume":last[5],"prior_high20":prior20,"prior_high55":prior55,"volume_ratio50":last[5]/avg50 if avg50 else None})
        except Exception as e:report["failures"].append({"symbol":symbol,"error":str(e)})
    dates={x["date"] for x in report["symbols"]}
    report["status"]="PASS" if len(report["symbols"])==len(SYMBOLS) and not report["failures"] and len(dates)==1 else "PARTIAL_OR_FAILED"
    if report["status"]=="PASS":
        # Do not overwrite any original price CSV before all symbols validate.
        for symbol,values in prepared.items():
            tmp=OUT/(symbol+".csv.tmp")
            with tmp.open("w",newline="",encoding="utf-8") as f:
                writer=csv.writer(f);writer.writerow(["date","open","high","low","close","volume"]);writer.writerows(values)
        for symbol in SYMBOLS:
            (OUT/(symbol+".csv.tmp")).replace(OUT/(symbol+".csv"))
    if report["status"]=="PASS":
        (OUT/"alpaca_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        (OUT/"alpaca_failure.json").unlink(missing_ok=True)
    else:
        # Keep last verified cache intact on a failed incremental attempt.
        (OUT/"alpaca_failure.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        if not (OUT/"alpaca_audit.json").exists():
            (OUT/"alpaca_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({"status":report["status"],"count":len(report["symbols"]),"failures":report["failures"]}))
    if report["status"]!="PASS":raise SystemExit(2)
if __name__=="__main__":
    try:collect()
    except Exception as e:
        OUT.mkdir(exist_ok=True,parents=True)
        failure={"status":"FAIL","error_type":type(e).__name__,"error":str(e),
                 "generated_utc":dt.datetime.now(dt.timezone.utc).isoformat()}
        (OUT/"alpaca_failure.json").write_text(json.dumps(failure,ensure_ascii=False,indent=2))
        if not (OUT/"alpaca_audit.json").exists():
            (OUT/"alpaca_audit.json").write_text(json.dumps(failure,ensure_ascii=False,indent=2))
        raise
