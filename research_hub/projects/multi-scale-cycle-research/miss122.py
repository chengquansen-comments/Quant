from ranking120 import load,pd,np,Path,write
from opening29 import bars,touch
from screen import prices
def build():
    h,ix=load()
    z=h.loc[ix].copy()
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=h[h.end<q.start_time]
        assert len(tr)>=500
        for k in ["DG","Down"]:
            z.loc[g.index,k+"_flag"]=g[k].ge(tr[k].quantile(.80)).astype(float)
    assert z.DG_flag.sum()==231 and z.Down_flag.sum()==292
    d=bars()
    pos=d.index.get_indexer(z.index)
    z["anchor"]=d.index[pos-1]
    q=touch(d,.05)
    z["first"]=q.reindex(z.anchor)["first"].values
    z["hit_day"]=pd.Series(d.index[pos-1+z["first"].values],index=z.index).where(z.y.eq(1))
    w=pd.read_csv(".local/r67-5.csv",parse_dates=["origin","hit"],index_col="origin")
    z=z.join(w[["hit","slot"]],on="anchor")
    ok=z.slot.notna()
    assert z.loc[ok,"hit"].equals(z.loc[ok,"hit_day"])
    assert z["first"].gt(0).eq(z.y).all()
    z["early"]=z.slot.isin(["open","first15","second15"])
    c=d.copy()
    c.high=c.close
    miss=touch(c,.05)["first"].eq(0)
    px=prices["SOXX"]
    proxy=px.rolling(5).min().shift(-5).gt(px*.95)
    z["both"]=z.y.eq(1)&(miss&proxy).reindex(z.anchor).values
    z["timing"]=np.select([~ok,z.y.eq(0),z.early],["incomplete","no_touch","early"],default="later")
    return z
def timing(z):
    rows=[]
    for group,g in [("all",z),*z.groupby("timing")]:
        for name,u in [("any",g),("first",g[g["first"].eq(1)]),("later_day",g[g["first"].gt(1)])]:
            for sel,a in [("all",u),("miss_both",u[u.both])]:
                if a.empty:
                    continue
                r=dict(group=group,day=name,subset=sel,n=len(a),events=int(a.y.sum()))
                for k in ["Down","DG"]:
                    v=a[k+"_flag"].astype(bool)
                    r[k+"_high"]=int(v.sum())
                    r[k+"_missed"]=int(a.y[~v].sum())
                rows.append(r)
    a=pd.DataFrame(rows)
    write(a,"r121/timing.csv")
    print(a[(a.day=="any")&(a.subset=="all")].to_string(index=False))
def groups(z):
    us=prices["SOXS"].index
    rows=[]
    for name,w in [("all",z),*z.groupby(z.index.year)]:
        for k in ["Down","DG"]:
            high=w[k+"_flag"].astype(bool)
            rows.append(dict(period=name,model=k,n=len(w),high=int(high.sum()),prevalence=high.mean(),
                hit_rate=w.y[high].mean(),event_coverage=w.y[high].sum()/w.y.sum(),false_rate=high[w.y.eq(0)].mean()))
    write(pd.DataFrame(rows),"r122/annual.csv")
    v=z[z.y.eq(1)].copy()
    ix=v.hit_day.sort_values().unique()
    clock=us.get_indexer(ix)
    assert min(clock)>=0
    grp=pd.Series(np.cumsum(np.r_[True,np.diff(clock)>5]),index=ix)
    v["episode"]=v.hit_day.map(grp)
    rows=[]
    for by in ["hit_day","episode"]:
        for k in ["Down","DG"]:
            a=v.groupby(by)[k+"_flag"].mean()
            rows.append(dict(unit=by,model=k,n=len(a),all=int(a.eq(1).sum()),any=int(a.gt(0).sum()),
                             none=int(a.eq(0).sum()),equal_weight=a.mean()))
    write(pd.DataFrame(rows),"r122/clusters.csv")
    print(pd.DataFrame(rows).to_string(index=False))
if __name__=="__main__":
    for f in ("r121","r122"):
        Path(f).mkdir(exist_ok=True)
    z=build()
    timing(z)
    groups(z)
