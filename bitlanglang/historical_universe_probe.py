#!/usr/bin/env python3
"""Diagnostic only: verify whether Binance Data Vision bucket permits historical symbol enumeration."""
import urllib.request,urllib.parse,xml.etree.ElementTree as ET,json,datetime as dt,pathlib
BASE="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
results=[]
for params in [{"list-type":"2","prefix":"data/spot/monthly/klines/","delimiter":"/","max-keys":"20"},
               {"prefix":"data/spot/monthly/klines/","delimiter":"/","max-keys":"20"},
               {"list-type":"2","prefix":"data/spot/monthly/klines/","max-keys":"5"}]:
 url=BASE+"?"+urllib.parse.urlencode(params)
 item={"url":url}
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"application/xml"}),timeout=25) as r:
   body=r.read(180000);item["http_status"]=r.status;item["content_type"]=r.headers.get("Content-Type");item["sample"]=body[:600].decode("utf-8","replace")
  try:
   root=ET.fromstring(body)
   item["root"]=root.tag
   item["common_prefixes"]=[x.text for x in root.findall(".//{*}CommonPrefixes/{*}Prefix")][:25]
   item["keys"]=[x.text for x in root.findall(".//{*}Contents/{*}Key")][:10]
   item["next_token"]=root.findtext(".//{*}NextContinuationToken")
  except ET.ParseError: pass
 except Exception as ex:item["error"]=str(ex)
 results.append(item)
 print(json.dumps(item,ensure_ascii=False),flush=True)
out=pathlib.Path("bitlanglang/historical_universe_probe.json")
out.write_text(json.dumps({"utc":dt.datetime.now(dt.timezone.utc).isoformat(),"results":results},indent=2,ensure_ascii=False),encoding="utf8")

# Separate deterministic archive anomaly probe: no backtest fallback.
import io,csv,zipfile
axurl="https://data.binance.vision/data/spot/monthly/klines/AXSUSDT/1d/AXSUSDT-1d-2026-02.zip"
try:
 with urllib.request.urlopen(axurl,timeout=30) as a:raw=a.read()
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  rows=list(csv.reader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.endswith(".csv"))))))
 times=[]
 for row in rows:
  try:
   ts=int(row[0]);ts=ts//1000 if ts>10**14 else ts
   times.append((ts,row[:7]))
  except (IndexError,ValueError):continue
 for i in range(1,len(times)):
  delta=times[i][0]-times[i-1][0]
  if delta<=0 or delta%86400000!=0:
   print("AXS_2026_FEB_ANOMALY",i,"delta_ms",delta,
    "previous",times[i-1],"current",times[i],flush=True)
 print("AXS_2026_FEB_ROWS",len(times),flush=True)
except Exception as ex:print("AXS_PROBE_FAILED",type(ex).__name__,str(ex),flush=True)
