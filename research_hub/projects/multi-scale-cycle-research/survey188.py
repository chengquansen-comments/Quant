"""Bounded one-off vintage requests. Reject replies that silently substitute today's archive."""
from concurrent.futures import ThreadPoolExecutor
import io,time,urllib.request,hashlib
from pathlib import Path
import pandas as pd
import numpy as np
from signals21 import write
cache=Path(".local/survey188")
keys=["DRTSCILM","DRSDCILM","DGS2"]
quarters=list(pd.period_range("2001Q3","2026Q3",freq="Q"))
def get(pair):
    q,k=pair
    t=q.end_time.normalize()
    first=(q.start_time-pd.DateOffset(months=1)).date()
    dest=cache/f"{q}-{k}.csv"
    url=f"https://alfred.stlouisfed.org/graph/alfredgraph.csv?id={k}&vintage_date={t.date()}&cosd={first}&coed={t.date()}"
    meta=dict(quarter=str(q),series=k,requested=str(t.date()))
    b=None
    for j in range(2):
        try:
            if dest.exists():
                b=dest.read_bytes()
            else:
                b=urllib.request.urlopen(url,timeout=18).read(100000)
                if b.startswith(b"observation_date"):
                    dest.write_bytes(b)
            break
        except Exception as e:
            code=getattr(e,"code",None)
            if code in (403,404,429,451) or j==1:
                return dict(**meta,status=str(code or "network_error"))
            time.sleep(1)
    if not b.startswith(b"observation_date"):
        return dict(**meta,status="unexpected_format")
    a=pd.read_csv(io.BytesIO(b),index_col=0,parse_dates=[0])
    meta.update(sha256=hashlib.sha256(b).hexdigest(),header=a.columns[0])
    if a.columns[0]!=k+"_"+t.strftime("%Y%m%d"):
        return dict(**meta,status="wrong_vintage")
    s=a.iloc[:,0].dropna()
    if s.empty or not s.index.is_unique or not s.index.is_monotonic_increasing or s.index.max()>t:
        return dict(**meta,status="missing_date")
    if k!="DGS2":
        if q.start_time not in s.index:
            return dict(**meta,status="no_survey")
        return dict(**meta,status="OK",value=s[q.start_time],latest=str(q.start_time.date()))
    left=s[s.index<q.start_time]
    if left.empty or (t-s.index[-1]).days>10 or (q.start_time-left.index[-1]).days>10:
        return dict(**meta,status="rate_gap")
    return dict(**meta,status="OK",value=s.iloc[-1]-left.iloc[-1],latest=str(s.index[-1].date()),prior=str(left.index[-1].date()))

def run():
    cache.mkdir(exist_ok=True,parents=True)
    registry=Path("r188/vintages.csv")
    if registry.exists():
        old=pd.read_csv(registry,dtype=str,keep_default_na=False)
        pairs=[(pd.Period(r.quarter),r.series) for r in old.itertuples() if r.status=="OK"]
        a=pd.DataFrame([get(pair) for pair in pairs])
        assert a.sha256.tolist()==old.loc[old.status=="OK","sha256"].tolist()
        assert a.status.eq("OK").all()
    else:
        rows=[]
        pairs=[(q,k) for q in reversed(quarters) for k in keys]
        with ThreadPoolExecutor(max_workers=3) as pool:
            for item in pool.map(get,pairs):
                rows.append(item)
                if len(rows)%30==0:
                    print(len(rows),sum(t["status"]=="OK" for t in rows),flush=True)
        a=pd.DataFrame(rows)
        a.to_csv(cache/"first_pull.csv",index=False,lineterminator="\n")
        print(a.groupby(["series","status"]).size())
    return a
if __name__=="__main__":
    run()
