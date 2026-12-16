"""OIL-HIGH 1.0. Same-vintage rolling maxima and prior peak distances."""
from month437 import pd,np,archives,monthly,urls,Extension,out,rates
lengths=[36,24,12]
def high(s):
    if s.isna().any():return np.nan
    return float(s.iloc[-1]-s.iloc[:-1].max())
def run():
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    sha=pd.read_csv("r437/months.csv",index_col="vintage").sha256
    rows=[];recheck=[]
    price={}
    for v,meta in sorted(pages.items()):
        t=v+1
        if t>pd.Period("2026-11"):continue
        x,report=monthly(v,meta,rates+["OILPRICEx","CPIAUCSL","INDPRO"])
        assert sha.loc[str(v)]==report["sha256"]
        end=t-2
        grid=pd.period_range(end-36,end,freq="M")
        o=x.reindex(grid)
        assert o.OILPRICEx.dropna().min()>0 and o.CPIAUCSL.dropna().min()>0
        raw=100*np.log(x.OILPRICEx)
        adjusted=raw-100*np.log(x.CPIAUCSL)
        price[t]={"nominal":raw,"real":adjusted}
        changes=o.iloc[-1]-o.iloc[-4]
        reading=dict(origin=t,asof=v,end=end,source=meta[-1],I=100*np.log(o.INDPRO.iloc[-1]/o.INDPRO.iloc[-4]),
                P=100*np.log(o.CPIAUCSL.iloc[-1]/o.CPIAUCSL.iloc[-4]),M=changes.FEDFUNDS,C=changes.BAA-changes.AAA,
                spread=o.BAA.iloc[-1]-o.AAA.iloc[-1],slope=o.GS10.iloc[-1]-o.TB3MS.iloc[-1],
                oil=o.OILPRICEx.iloc[-1],deflator=o.CPIAUCSL.iloc[-1])
        for name,s in price[t].items():
            for h in lengths:
                a=s.reindex(grid[-1-h:])
                gap=high(a)
                real=adjusted.reindex(grid[-13:])
                rows.append(dict(**reading,mode=name,window=h,gap=gap,shock=max(gap,0) if np.isfinite(gap) else None,
                         change1=real.iloc[-1]-real.iloc[-2],change3=real.iloc[-1]-real.iloc[-4],
                         change12=real.iloc[-1]-real.iloc[0],rms=np.sqrt(np.mean(np.diff(real.to_numpy())**2))))
    f=pd.DataFrame(rows).sort_values(["mode","window","origin"])
    counts=[];panels=[]
    for (name,h),g in f.groupby(["mode","window"]):
        x=g.copy()
        active=x.gap.gt(0);valid=x.gap.notna()
        consecutive=x.origin.shift()+1==x.origin
        start=active&(~active.shift(fill_value=False)|~consecutive)
        quiet=valid&~active
        idle=quiet&(~quiet.shift(fill_value=False)|~consecutive)
        x["episode"]=start.cumsum().where(active)
        x["rest"]=idle.cumsum().where(quiet)
        x["first"]=start&valid.shift(fill_value=False)&consecutive
        x["entry_unknown"]=start&~x["first"]
        panels.append(x)
        counts.append(dict(mode=name,window=h,n=sum(valid),before=sum(x.origin<pd.Period("2015-02")),positive=sum(active),
                   quiet=sum(quiet),episodes=sum(start),entries=x["first"].sum(),years=x[active].origin.dt.year.nunique(),quiet_runs=sum(idle)))
        for r in x[valid].itertuples():
            for delay in [1,12]:
                t=r.origin+delay
                if t not in price:continue
                revised=high(price[t][name].reindex(pd.period_range(r.end-h,r.end,freq="M")))
                if np.isfinite(revised):
                    recheck.append(dict(mode=name,h=h,delay=delay,origin=r.origin,initial=r.gap,later=revised,
                                    changed=(r.gap>0)!=(revised>0)))
    d=pd.concat(panels,ignore_index=True)
    out(d,"r1177/inputs.csv")
    out(pd.DataFrame(counts),"r1177/support.csv")
    out(pd.DataFrame(recheck),"r1178/revision.csv")
    v=d[d.shock.gt(0)]
    out(v.groupby(["mode","window","episode"]).agg(start=("origin","min"),end=("origin","max"),n=("origin","size"),
              first_observed=("first","sum"),peak=("shock","max"),growth=("I","mean"),price=("P","mean"),rate=("M","mean"),
              credit=("C","mean")).reset_index(),"r1178/episodes.csv")
    print(pd.DataFrame(counts).to_string(index=False))
if __name__=="__main__":run()
