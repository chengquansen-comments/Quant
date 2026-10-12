#!/usr/bin/env python3
"""Alpaca SIP daily-bar collector; fail closed; no credential persistence."""
import os,json,csv,datetime as dt,time,pathlib,urllib.parse,urllib.request,urllib.error
from zoneinfo import ZoneInfo
ROOT=pathlib.Path(__file__).resolve().parent
OUT=ROOT/"output"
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
    today=dt.datetime.now(ZoneInfo("America/New_York")).date()
    start=(today-dt.timedelta(days=650)).isoformat()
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
    result={s:[] for s in SYMBOLS};token=None;pages=0
    while True:
        params={"symbols":",".join(SYMBOLS),"timeframe":"1Day","start":start,"end":end,"feed":"sip","adjustment":"split","limit":"10000"}
        if token:params["page_token"]=token
        url="https://data.alpaca.markets/v2/stocks/bars?"+urllib.parse.urlencode(params)
        request=urllib.request.Request(url,headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request,timeout=45) as response:body=json.load(response)
                break
            except urllib.error.HTTPError as e:
                if e.code in (401,403):
                    detail=e.read(2048).decode("utf-8","replace")
                    try: detail=json.loads(detail).get("message","unknown")
                    except (ValueError,AttributeError): detail="unknown"
                    raise RuntimeError("ALPACA_SIP_HTTP_"+str(e.code)+": "+str(detail)[:300]) from None
                if e.code not in (429,500,502,503,504) or attempt==4:raise
                time.sleep(min(2**attempt,8))
        for symbol,rows in body.get("bars",{}).items():
            if symbol in result:result[symbol].extend(rows)
        pages+=1;token=body.get("next_page_token")
        if not token:break
        if pages>1000:raise RuntimeError("PAGINATION_GUARD")
    OUT.mkdir(exist_ok=True,parents=True)
    report={"provider":"alpaca","feed":"sip","adjustment":"split","generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"status":"FAIL","pages":pages,"symbols":[],"failures":[]}
    for symbol,rows in result.items():
        try:
            clean={}
            for x in rows:
                date=dt.datetime.fromisoformat(x["t"].replace("Z","+00:00")).astimezone(ZoneInfo("America/New_York")).date()
                if date>=today:continue
                if not (0<x["l"]<=min(x["o"],x["c"])<=max(x["o"],x["c"])<=x["h"] and x["v"]>=0):raise ValueError("INVALID_OHLCV")
                clean[date.isoformat()]=[date.isoformat(),x["o"],x["h"],x["l"],x["c"],x["v"]]
            values=[clean[k] for k in sorted(clean)]
            if len(values)<220:raise ValueError("INSUFFICIENT_BARS_"+str(len(values)))
            if (today-dt.date.fromisoformat(values[-1][0])).days>7:raise ValueError("STALE_LAST_BAR")
            with (OUT/(symbol+".csv")).open("w",newline="") as f:
                writer=csv.writer(f);writer.writerow(["date","open","high","low","close","volume"]);writer.writerows(values)
            last=values[-1];prior20=max(x[2] for x in values[-21:-1]);prior55=max(x[2] for x in values[-56:-1])
            avg50=sum(x[5] for x in values[-51:-1])/50
            report["symbols"].append({"symbol":symbol,"date":last[0],"bars":len(values),"close":last[4],"volume":last[5],"prior_high20":prior20,"prior_high55":prior55,"volume_ratio50":last[5]/avg50 if avg50 else None,"breakout20":last[4]>prior20 and last[5]>avg50,"breakout55":last[4]>prior55 and last[5]>avg50})
        except Exception as e:report["failures"].append({"symbol":symbol,"error":str(e)})
    dates={x["date"] for x in report["symbols"]}
    report["status"]="PASS" if len(report["symbols"])==len(SYMBOLS) and not report["failures"] and len(dates)==1 else "PARTIAL_OR_FAILED"
    (OUT/"alpaca_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({"status":report["status"],"count":len(report["symbols"]),"failures":report["failures"]}))
    if report["status"]!="PASS":raise SystemExit(2)
if __name__=="__main__":
    try:collect()
    except Exception as e:
        OUT.mkdir(exist_ok=True,parents=True)
        (OUT/"alpaca_audit.json").write_text(json.dumps({"status":"FAIL","error":str(e)}))
        raise
