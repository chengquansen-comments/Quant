#!/usr/bin/env python3
"""Compliance-first connectivity preflight for paper-only public Binance APIs.

No proxy, alternate geography, account key, signing, trading, or fallback vendor.
A successful status check says nothing about legal eligibility; operator is
responsible for checking provider terms and local law for the runner location.
"""
import argparse
import json
import urllib.error
import urllib.request
import time
import re

ENDPOINTS={
  "binance_spot_public":"https://data-api.binance.vision/api/v3/time",
  "binance_usdm_public":"https://fapi.binance.com/fapi/v1/time",
  "binance_usdm_exchange_info":"https://fapi.binance.com/fapi/v1/exchangeInfo",
}

def check(request=None,timeout=7):
    result={}
    for name,url in ENDPOINTS.items():
        try:
            if request:
                payload=request(url)
            else:
                req=urllib.request.Request(url,headers={"User-Agent":"bitlanglang-paper-preflight/1.0"})
                with urllib.request.urlopen(req,timeout=timeout) as response:
                    if response.status!=200:
                        raise RuntimeError("HTTP_"+str(response.status))
                    payload=json.load(response)
            if name.endswith("_info"):
                good=isinstance(payload,dict) and isinstance(payload.get("symbols"),list) and len(payload["symbols"])>0
            else:
                good=isinstance(payload,dict) and isinstance(payload.get("serverTime"),int)
            result[name]={"ok":bool(good),"reason":"VALID_PUBLIC_RESPONSE" if good else "INVALID_RESPONSE"}
        except urllib.error.HTTPError as err:
            # Bounded public API error excerpt; never log headers, keys or proxies.
            try:
                raw=err.read(1000).decode("utf-8","replace")
            except (OSError, ValueError, AttributeError):
                raw=""
            body=re.sub(r"<[^>]*>"," ",raw)
            body=re.sub(r"\\s+"," ",body).strip()[:240]
            result[name]={"ok":False,"reason":"HTTP_"+str(err.code),
                          "category":"REGIONAL_OR_PROVIDER_RESTRICTION" if err.code in (403,451) else "HTTP_FAILURE",
                          "response_excerpt":body}
        except Exception as err:
            result[name]={"ok":False,"reason":type(err).__name__+":"+str(err)[:120],
                          "category":"PUBLIC_ENDPOINT_UNAVAILABLE"}
    ready=all(x["ok"] for x in result.values())
    return {"ready_for_public_market_checks":ready,"checks":result,
            "no_orders_or_account_credentials":True,
            "meaning":"Connectivity only; does not establish permission or continuous uptime",
            "checked_at_utc_unix_ms":int(time.time()*1000)}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",default=None)
    args=p.parse_args()
    out=check()
    encoded=json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)
    print(encoded)
    if args.output:
        from pathlib import Path
        dst=Path(args.output)
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_text(encoded+"\n",encoding="utf8")
    raise SystemExit(0 if out["ready_for_public_market_checks"] else 4)
