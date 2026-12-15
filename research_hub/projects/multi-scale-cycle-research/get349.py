from extend194 import latest,storage,ThreadPoolExecutor
from minute173 import pd,archive,Path,hashlib
def requests():
    months=pd.period_range("2025-09","2026-11",freq="M").astype(str).tolist()
    for k in ["HYPEUSDT","SOLUSDT","ETHUSDT"]:
        for m in months+[f"2026-12-{i:02}" for i in range(1,5)]:
            if k!="HYPEUSDT" and m<="2026-10":
                p=archive(k,m)
            else:
                p=storage/f"{k}-1m-{m}.zip"
            yield k,m,p
if __name__=="__main__":
    tasks=[(k,m) for k,m,p in requests() if p.parent==storage]
    with ThreadPoolExecutor(3) as pool:out=list(pool.map(latest,tasks))
    print(pd.DataFrame(out).groupby(["asset","status"]).size())
