from spot223 import pd,root,hashlib,urllib,Path,ThreadPoolExecutor
cache=Path(".local/spot270")
def files():
    periods=[str(m) for m in pd.period_range("2024-01","2026-11",freq="M")]+[f"2026-12-{i:02}" for i in range(1,13)]
    for k in ["BTCUSDT","ETHUSDT"]:
        for m in periods:
            name=f"{k}-5m-{m}.zip"
            yield k,m,(root/name if k=="BTCUSDT" and "2024-04"<=m<="2026-10" and (root/name).exists() else cache/name)
def pull(it):
    k,m,p=it
    kind="monthly" if len(m)==7 else "daily"
    assert p.parent==cache or (p.exists() and Path(str(p)+".CHECKSUM").exists())
    try:
        for file in [Path(str(p)+".CHECKSUM"),p]:
            if not file.exists():
                url=f"https://data.binance.vision/data/spot/{kind}/klines/{k}/5m/{file.name}"
                with urllib.request.urlopen(url,timeout=20) as r:b=r.read(4000000)
                if file==p:assert hashlib.sha256(b).hexdigest()==Path(str(p)+".CHECKSUM").read_text().split()[0]
                else:assert len(b.split()[0])==64
                file.write_bytes(b)
        return True
    except Exception as e:
        print(k,m,type(e).__name__,str(e)[:80],flush=True)
        return False
if __name__=="__main__":
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:ok=list(pool.map(pull,files()))
    print(sum(ok),len(ok))
