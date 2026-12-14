from notices307 import ROOT,read,pd,np,write,Path,json,hashlib
from opening29 import bars,touch
def active():
    m=read(ROOT/"manifest.json")
    assert hashlib.sha256((ROOT/"manifest.json").read_bytes()).hexdigest()==read("r66/checks.json")["manifest"]
    rows=[]
    for pg in m["pages"]:
        b=(ROOT/pg["path"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==pg["sha256"]
        rows+=json.loads(b)["bars"]["SOXS"]
    x=pd.DataFrame(rows).drop_duplicates()
    ts=pd.to_datetime(x.t,utc=True).dt.tz_convert("America/New_York")
    x["minute"]=ts.dt.hour*60+ts.dt.minute
    x["day"]=ts.dt.tz_localize(None).dt.normalize()
    g=pd.read_csv(".local/r309-SOXS.csv",parse_dates=[0],index_col=0)
    d=bars()
    b=x[x.minute.isin([495,510])&x.day.isin(g.index)]
    assert len(b)==2*len(g) and b.n.gt(0).all()
    def series(k):return b.pivot(index="day",columns="minute",values=k).loc[g.index]
    h=series("h")
    y=np.log(np.log(h.max(axis=1)/series("l").min(axis=1)))
    assert np.max(abs(y-g.y))<1e-12
    prev=d.close.shift()
    fee=d.index.to_series().diff().dt.days*.05/365
    loss=h.div(prev.loc[g.index],axis=0).mul(1.00036).add(fee.loc[g.index]-1,axis=0).clip(lower=0)
    g["pre"]=loss[495]
    g["post"]=loss[510]
    g["step"]=(g.post-g.pre).clip(lower=0)
    g["peak"]=loss.max(axis=1)
    g["hit"]=g.peak.ge(.15)
    g["regular"]=(d.high*1.00036/prev+fee-1).ge(.15)
    r=touch(d,.05)
    r.index=d.index[1:len(r)+1]
    g["five"]=r["first"].gt(0).astype(float).reindex(g.index)
    return g
def report(g):
    rows=[]
    for period,z in [("all",g),*g.groupby(g.index.year)]:
        for key,d in z.groupby("scheduled"):
            rows.append(dict(period=period,scheduled=key,n=len(d),pre_open=d.hit.sum(),regular=d.regular.sum(),
                both=(d.hit&d.regular).sum(),pre_without_regular=(d.hit&~d.regular).sum(),mature=d.five.count(),
                five=d.five.sum(),five_after_pre=d.five[d.hit].sum(),pre_bps=d.pre.mean()*1e4,post_bps=d.post.mean()*1e4,
                peak_bps=d.peak.mean()*1e4,raised=d.step.gt(0).sum(),step_bps=d.step.mean()*1e4))
    return pd.DataFrame(rows)
def compare(g):
    event=g[g.scheduled.eq(1)].index
    ordinary=g[g.scheduled.eq(0)].index
    z=pd.Timedelta(days=7)
    d=event[(event+z).isin(ordinary)&(event-z).isin(ordinary)]
    rows=[]
    for period,ix in [("all",d),*d.to_series().groupby(d.year)]:
        for key in ["pre","post","step","peak"]:
            s=g.loc[ix,key]
            c=(g.loc[ix+z,key].values+g.loc[ix-z,key].values)/2
            v=s-c
            rows.append(dict(period=period,metric=key,n=len(v),positive=v.gt(0).sum(),announced_bps=s.mean()*1e4,
                normal_bps=c.mean()*1e4,diff_bps=v.mean()*1e4,omit2=v.drop(v.nlargest(2).index).mean()*1e4,
                max_day=v.idxmax().date(),top_share=v.nlargest(2).sum()/v.clip(lower=0).sum() if v.gt(0).any() else None))
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in (314,315):Path(f"r{n}").mkdir(exist_ok=True)
    g=active()
    a=report(g)
    b=compare(g)
    write(a,"r314/events.csv")
    write(b,"r315/paired.csv")
    print(a.head(2).to_string(index=False),b.head(4).to_string(index=False),sep="\n")
