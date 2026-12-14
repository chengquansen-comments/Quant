from meeting292 import pd,np,Path,write,source,read,archive,parse,local,lock,prepare
from new297 import assets
def days():
    a=pd.read_csv("r292/matches.csv",index_col=0,parse_dates=[0])
    assert a.valid.all()
    t=a[a.matched].index
    index=a.index.union(t-pd.Timedelta(days=7)).union(t+pd.Timedelta(days=7))
    return a.index,t,index
def shifts(t):
    return t-pd.Timedelta(days=7),t+pd.Timedelta(days=7)
def sip(index):
    a,b=source()
    assert b["manifest"]==read("r66/checks.json")["manifest"]
    x=a.set_index(["day","slot"]).reindex(pd.MultiIndex.from_product([index,range(26)]))[["o","h","l","c"]]
    assert x.gt(0).all(axis=None)
    return x.values.reshape(len(index),26,4)
def mark(k,d):
    t=(d+pd.Timedelta(minutes=570)).tz_localize("America/New_York").tz_convert("UTC").tz_localize(None)
    ticks=pd.DatetimeIndex((t.values[:,None]+np.arange(390)*np.timedelta64(1,"m")).flatten()).tz_localize("UTC")
    z=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(z,"r174/"+k+".json")
    assert z.loc[d].rv.notna().all()
    m=pd.read_csv("r173/pages.csv")
    a=pd.concat([parse(archive(k,r.month),r.sha) for r in m[m.symbol.eq(k)&m.month.isin(d.strftime("%Y-%m"))].itertuples()])
    y=a[~a.index.duplicated(keep=False)].reindex(ticks)
    assert y.gt(0).all(axis=None)
    return y.values.reshape(len(d),390,4)
def analyze():
    events,t,index=days()
    rows=[]
    prev,post=shifts(t)
    for k in assets:
        u=sip(index) if k=="SOXS" else mark(k,index)
        size=1 if k=="SOXS" else 15
        a=pd.DataFrame(index=index)
        for key,start in [("morning",3),("midday",10),("meeting",17)]:
            b=u[:,start*size:(start+7)*size]
            a[key]=np.log(b[:,:,1].max(axis=1)/b[:,:,2].min(axis=1))
        a["difference"]=a.meeting-(a.morning+a.midday)/2
        d=a.loc[t]-(a.loc[prev].values+a.loc[post].values)/2
        old=pd.read_csv(".local/r292.csv",parse_dates=["day"]).set_index("day")
        assert np.allclose(old[old.asset.eq(k)].loc[t,"whole_range_contrast"],d.meeting,atol=1e-13,rtol=0)
        for period,g in [("all",d),*d.groupby(d.index.year)]:
            for col in a:
                z=g[col]
                rows.append(dict(asset=k,period=period,window=col,n=len(z),higher=z.gt(0).sum(),all_events=a.loc[events,col].mean() if period=="all" else None,
                    matched=a.loc[z.index,col].mean(),delta=z.mean(),omit_two=z.drop(z.nlargest(2).index).mean(),
                    top=z.idxmax().date(),top_share=z.nlargest(2).sum()/z.clip(lower=0).sum() if z.gt(0).any() else None))
    return pd.DataFrame(rows)
if __name__=="__main__":
    Path("r298").mkdir(exist_ok=True)
    b=analyze()
    write(b,"r298/windows.csv")
    print(b[b.period=="all"].round(5).to_string(index=False))
