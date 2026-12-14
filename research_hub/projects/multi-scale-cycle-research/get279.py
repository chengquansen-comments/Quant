from venue95 import Path,pd,time,urllib,json,ThreadPoolExecutor
cache=Path(".local/usd279")
def tasks():
    for k in ["btcusd","ethusd"]:
        for step,length in [(86400,900),(900,10)]:
            for d in pd.date_range("2024-01-01","2026-12-12",freq=f"{length}D"):
                end=min(pd.Timestamp("2026-12-12"),d+pd.Timedelta(days=length-1))
                yield k,step,d,end,cache/f"{k}-{step}-{d.date()}.json"
def get(task):
    k,step,d,end,p=task
    if p.exists():return True
    limit=((end-d).days+1)*86400//step
    cutoff=int((end+pd.Timedelta(days=1)).timestamp())-1
    u=f"https://www.bitstamp.net/api/v2/ohlc/{k}/?step={step}&limit={limit}&end={cutoff}"
    try:
        with urllib.request.urlopen(u,timeout=18) as r:x=json.load(r)["data"]
        assert x["pair"].lower().replace("/","")==k and len(x["ohlc"])>0
        p.write_bytes(json.dumps(x,sort_keys=True,separators=(",",":")).encode())
        time.sleep(.35)
        return True
    except Exception as e:
        print(k,d.date(),repr(e)[:120],flush=True)
        return False
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:ok=list(pool.map(get,tasks()))
    print(sum(ok),len(ok))
