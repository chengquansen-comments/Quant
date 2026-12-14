from pathlib import Path
import datetime as dt,urllib.request,json,hashlib,time,concurrent.futures
cache=Path(".local/fund246")
starts={"BTCUSDT":"2020-01-01","ETHUSDT":"2020-01-01","SOLUSDT":"2021-09-01","HYPEUSDT":"2025-09-01"}
url="https://api.bybit.com/v5/market/funding/history?category=linear&symbol={}&limit=200&endTime={}"
def ms(k):return int(dt.datetime.fromisoformat(k).replace(tzinfo=dt.timezone.utc).timestamp()*1000)
def pull(k):
    end=ms("2026-10-22")-1
    for i in range(70):
        f=cache/f"{k}-{end}.json"
        if not f.exists():
            with urllib.request.urlopen(url.format(k,end),timeout=20) as r:
                obj=json.loads(r.read())
            if obj["retCode"]!=0 or obj["result"]["category"]!="linear":raise ValueError(str(obj.get("retMsg")))
            arr=obj["result"]["list"]
            assert all(x["symbol"]==k for x in arr)
            f.write_bytes(json.dumps(arr,sort_keys=True,separators=(",",":")).encode())
            time.sleep(.28)
        arr=json.loads(f.read_bytes())
        if not arr:break
        ticks=[int(x["fundingRateTimestamp"]) for x in arr]
        assert max(ticks)<=end and ticks==sorted(set(ticks),reverse=True)
        end=min(ticks)-1
        if end<ms(starts[k]):break
    print(k,i+1,end,flush=True)
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        jobs=[pool.submit(pull,k) for k in starts]
        for j in concurrent.futures.as_completed(jobs):
            try:j.result()
            except Exception as e:print(type(e).__name__,str(e)[:100],flush=True)
