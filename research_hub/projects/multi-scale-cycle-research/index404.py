from proxy401 import frames,rolling,first,pd,np,Path,write,prices
from signals21 import connect,lock
from extend393 import extract
from outside395 import assemble
from actions229 import archive
def inputs():
    db=connect("bars")
    t=db.sql("""select session,open,high,low,close from bars where source='alpaca' and adjustment='split'
        and interval='1d' and market='us_equity' and symbol='SOXX' and quality='PASS' order by session,available_at""").df().drop_duplicates()
    t.index=pd.to_datetime(t.pop("session"))
    assert t.index.is_unique and t.close.equals(prices["SOXX"]) and t.open.between(t.low,t.high).all() and t.close.between(t.low,t.high).all()
    lock(t,"r402/input.json")
    return t,extract()[0].loc[t.index]
def labels():
    t,d=inputs()
    f=frames()[0]
    assert f.index.equals(t.index[:-5])
    n=len(f)
    gap=rolling(d.index.to_series().diff().dt.days.iloc[1:])
    base=rolling(d.close.iloc[:-1])
    fee=np.cumsum(base*gap*.05/365,axis=1)
    real=(rolling(d.high.iloc[1:])*1.00036+fee)/base[:,[0]]-1
    assert (first(real>=.15)==f.actual).all()
    ret=rolling((1-3*t.close.pct_change()).iloc[1:])
    hi=rolling((1-3*(t.low/t.close.shift()-1)).iloc[1:])
    assert min(ret.min(),hi.min())>0
    prev=np.c_[np.ones(n),ret.cumprod(1)[:,:-1]]
    pred=prev*hi*1.00036+np.cumsum(prev*gap*.05/365,axis=1)-1
    daily=(base*hi*1.00036+fee)/base[:,[0]]-1
    f["proxy_low"]=first(rolling(t.low.iloc[1:])<=t.close.values[:-5,None]*.95)
    f["replica"]=first(pred>=.15)
    f["one_day"]=first(daily>=.15)
    f["real_loss"]=real.max(1)
    f["replica_loss"]=pred.max(1)
    f["one_day_loss"]=daily.max(1)
    f["distance"]=(f.real_loss-.15).abs()
    f["boundary"]=np.select([t.index[5:]<pd.Timestamp("2021-06-21"),t.index[1:-4]>=pd.Timestamp("2021-08-25"),
        (t.index[1:-4]>=pd.Timestamp("2021-06-21"))&(t.index[5:]<pd.Timestamp("2021-08-25"))],["prior","after","misaligned"],default="cross")
    actions=archive()[2]
    ex=pd.to_datetime(actions.ex_date)
    f["action"]=rolling(t.index[1:].isin(ex)).any(1)
    f["split"]=rolling(t.index[1:].isin(ex[actions.kind.eq("reverse_splits")])).any(1)
    return f
methods=["closing","proxy_close","proxy_low","replica","one_day"]
def compare(f):
    out=[]
    for key,g in [("all",f),*f.groupby(f.index.year),*f.groupby("boundary"),*[("phase"+str(k),z) for k,z in f.groupby("phase")]]:
        a=g.actual.gt(0)
        for m in methods:
            v=g[m].gt(0)
            out.append(dict(period=key,method=m,n=len(g),hits=a.sum(),days=g.hit.nunique(),signals=v.sum(),
                missed=(a&~v).sum(),miss_dates=g.hit[a&~v].nunique(),false=(v&~a).sum(),
                wrong_first=(a&v&g.actual.ne(g[m])).sum(),mismatch=(a!=v).sum()))
    return pd.DataFrame(out)
def mistakes(f):
    out=[]
    for m in methods:
        mask=f.actual.gt(0)!=f[m].gt(0)
        z=f[mask]
        row=dict(method=m,n=len(z),action_overlap=z.action.sum(),split_overlap=z.split.sum(),median_distance=z.distance.median(),
            largest_distance=z.distance.max(),worst=z.distance.idxmax().date())
        if m in ("replica","one_day"):
            error=f[m+"_loss"]-f.real_loss
            row.update(mean_abs_bp=error.abs().mean()*1e4,max_abs_bp=error.abs().max()*1e4,largest_day=error.abs().idxmax().date())
        out.append(row)
    return pd.DataFrame(out)
def scoring(f):
    prices_frame=assemble()
    raw=pd.read_csv(".local/r102.csv",parse_dates=[0],index_col=0)
    days=prices_frame.index
    orig=days[days.get_indexer(raw.index)-1]
    assert len(orig)==950 and np.array_equal(raw.y,prices_frame.loc[orig,"y"])
    prices_frame.loc[orig,["B","Down"]]=raw[["B","Down"]].values
    rows=[]
    for name,v in [("old",f),("option_overlap",f.loc["2025-09-18":]),("new",frames()[1])]:
        z=prices_frame.loc[v.index].dropna(subset=["Down","B"])
        # R102 forecasts only; do not count earlier labels with no forecasts.
        v=v.loc[z.index]
        for m in ["actual","closing","proxy_close","proxy_low","replica"]:
            y=v[m].gt(0).astype(float)
            if m=="actual":assert y.eq(z.y).all()
            a=(z.Down-y)**2
            b=(z.B-y)**2
            rows.append(dict(period=name,method=m,n=len(v),events=int(y.sum()),down=a.mean(),complex_loss=b.mean(),
                gain=1-b.sum()/a.sum(),bias=y.mean()-z.B.mean()))
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in [402,403,404]:Path(f"r{n}").mkdir(exist_ok=True)
    f=labels()
    a=compare(f)
    b=mistakes(f)
    c=scoring(f)
    write(a,"r402/comparison.csv")
    write(b,"r403/errors.csv")
    write(f.loc[f.replica.ne(f.actual)|f.one_day.ne(f.actual)|f.proxy_low.ne(f.actual)].rename_axis("day").reset_index(),"r403/disagreements.csv")
    write(c,"r404/sensitivity.csv")
    print(a[a.period.eq("all")|a.period.eq("misaligned")].to_string(index=False))
    print(b.round(5).to_string(index=False))
    print(c.round(5).to_string(index=False))
