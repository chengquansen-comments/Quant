from gross241 import *
from screen import np,prices
def pairs():
    rows,facts=extract()
    available=[r for r in rows if r["status"]=="ok"]
    out=[]
    for r in available:
        prev=[u for u in available if u["symbol"]==r["symbol"] and 350<=(r["end"]-u["end"]).days<=380
            and u["accepted"]<r["accepted"]]
        x=dict(symbol=r["symbol"],accn=r["accn"],end=r["end"],accepted=r["accepted"],matches=len(prev))
        out.append(x)
        if len(prev)!=1:continue
        p=prev[0]
        gp={v for s,e,v in facts[r["accn"]]["GrossProfit"] if s==p["start"] and e==p["end"]}
        compare="absent" if not gp else "consistent" if gp=={p["gp"]} else "different"
        x.update(previous=p["accn"],comparison=compare,
            gross=r["gp"]/r["assets"]-p["gp"]/p["assets"],
            stock=r["inventory"]/r["assets"]-p["inventory"]/p["assets"])
    return pd.DataFrame(out)
def calendar():
    raw=gzip.decompress(Path("H:/Quant/data/local/ai_all_weather/market/raw/SOXX.json.gz").read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
    a=json.loads(raw)["chart"]["result"][0]
    c=pd.Series(a["indicators"]["quote"][0]["close"],index=pd.to_datetime(a["timestamp"],unit="s").normalize()).loc[:"2016-10-12"]
    assert c.index.is_unique and c.index.is_monotonic_increasing
    return c,prices["SOXX"]
def panel242():
    p=pairs()
    legacy,current=calendar()
    ix=legacy.index.append(current.index)
    accepted=pd.to_datetime(p.accepted,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    k=ix.searchsorted(accepted,side="right")+2
    p["known"]=[ix[i] if i<len(ix) else pd.NaT for i in k]
    valid=p[p.known.notna()]
    assert not valid.duplicated(["symbol","known"]).any()
    by={}
    for key in ["gross","stock"]:
        by[key]=pd.DataFrame({s:t.set_index("known")[key].reindex(ix,method="ffill",tolerance=pd.Timedelta(days=120))
            for s,t in valid.groupby("symbol")})
    return p,by
if __name__=="__main__":
    Path("r242").mkdir(exist_ok=True)
    p,by=panel242()
    write(p.drop(columns=["gross","stock"]),"r242/pairs.csv")
    print(p.matches.value_counts(),p.comparison.value_counts())
    z=p.dropna(subset=["gross","known"])
    print(len(z),z.known.nunique(),(z.known.value_counts()>1).sum())
    stats=[]
    for key,g in by.items():
        g=g.loc[z.known.unique()].sort_index()
        median=g.median(axis=1)
        loo=pd.DataFrame({k:g.drop(columns=k).median(axis=1) for k in g})
        flip=loo.mul(median,axis=0).lt(0).any(axis=1)
        for year,a in g.groupby(g.index.year):
            t=median.loc[a.index]
            stats.append(dict(measure=key,year=year,days=len(t),n4=a.count(axis=1).ge(4).sum(),
                min_firms=a.count(axis=1).min(),max_firms=a.count(axis=1).max(),pos=t.gt(0).sum(),
                neg=t.lt(0).sum(),loo_flip=flip.loc[a.index].sum()))
    b=pd.DataFrame(stats)
    write(b,"r242/coverage.csv")
    print(b.groupby("measure")[["days","n4","pos","neg","loo_flip"]].sum())
    print(b[b.measure=="gross"].tail(8).to_string(index=False))
