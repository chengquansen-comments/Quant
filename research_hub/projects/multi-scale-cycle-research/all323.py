from decompose316 import stock,events,pd,np,Path,write,bars
from notices307 import notices
from check319 import sources
def stats(period,label,x):
    def trim(v):return v.drop(v.abs().nlargest(2).index).mean()
    out=[]
    for name in ["signed","openclose","d","u"]:
        v=x[name]*1e4
        out.append(dict(period=period,group=label,metric=name,n=len(x),positive=v.gt(0).sum(),
            negative=v.lt(0).sum(),zero=v.eq(0).sum(),average_bps=v.mean(),median_bps=v.median(),
            drop_two=trim(v) if len(v)>2 else None))
    return out
def run():
    cal=events()
    g=sources()
    ix=cal.index
    x,_=stock(ix)
    prev=bars().close.shift().loc[ix].values
    a=cal.copy()
    a["signed"]=(x[:,1,3]-x[:,0,3])/prev
    a["openclose"]=(x[:,1,3]-x[:,1,0])/prev
    a["d"]=np.maximum(0,x[:,0,3]-x[:,1,2])*1.00036/prev
    a["u"]=np.maximum(0,x[:,1,1]-x[:,0,3])*1.00036/prev
    a["actual"]=a.index.isin(notices().day)
    paired=pd.read_csv(".local/r319.csv",index_col=0,parse_dates=[0])
    q=a.loc[g.index]
    assert (q.signed-g.signed).abs().max()<1e-14
    rows=[]
    for period,b in [("early",q.loc[:"2024"]),("late",q.loc["2025":]),*q.groupby(q.index.year)]:
        c=b[b.scheduled.eq(1)]
        for tag,t in [("all",c),("paired",c[c.index.isin(paired.index)]),("unpaired",c[~c.index.isin(paired.index)]),
            ("cpi",c[c.cpi==1]),("jobs",c[c.jobs==1]),("on_time",c[c.actual]),("missed",c[~c.actual]),("ordinary",b[b.scheduled==0])]:
            if len(t):rows+=stats(period,tag,t)
    valid=pd.read_csv(".local/r311-SOXS.csv",index_col=0,parse_dates=[0]).loc[:"2026-10-21"]
    v=a.loc[valid.index]
    assert v.scheduled.isna().sum()==57 and len(v)==445
    obs=v[v.actual]
    assert len(obs)==39
    cases=[("actual",obs),("covered",obs[obs.scheduled.notna()]),("unknown",obs[obs.scheduled.isna()]),
        ("unknown_ordinary",v[v.scheduled.isna()&~v.actual]),("missed",v[v.scheduled.eq(1)&~v.actual])]
    counts=[]
    for name,w in cases:counts+=stats("late",name,w)
    return pd.DataFrame(rows),pd.DataFrame(counts)
if __name__=="__main__":
    for n in (322,323):Path(f"r{n}").mkdir(exist_ok=True)
    a,b=run()
    write(a,"r322/notice.csv")
    write(b,"r323/actual.csv")
    print(a[(a.metric=="signed")&a.period.isin(["early","late"])].round(2).to_string(index=False))
    print(b[b.metric=="signed"].round(2).to_string(index=False))
