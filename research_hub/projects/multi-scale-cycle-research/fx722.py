"""US-FX-CLOCK 1.0. Historical release files for inputs, H.10 only for evaluation."""
from month437 import archives,urls,Extension,monthly,pd,np,out
from getfx722 import fx,root,sources
from long436 import assets
from pathlib import Path
cols={k:v[1:]+"x" for k,v in fx.items()}
side=pd.Series({k:(-1 if k=="GBP" else 1) for k in fx})
names=[*fx,"USD4"]
keys=["ip","infl","m","c"]
clock=pd.period_range("1999-09","2026-11",freq="M")
def h10():
    sources()
    x=pd.concat({k:pd.read_csv(root/(v+".csv"),index_col=0,parse_dates=[0]).iloc[:,0] for k,v in fx.items()},axis=1)
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.dropna().gt(0).all().all()
    z=np.log(x.dropna()).mul(side,axis=1)
    z["USD4"]=z.mean(axis=1)
    dates=z.index.to_period("M")
    rows=[]
    for t in clock:
        if t+5>clock[-1]:continue
        df=z[(dates>t)&(dates<=t+3)]
        counts=df.groupby(df.index.to_period("M")).size()
        assert len(counts)==3 and counts.min()>=15
        ret=100*(df.iloc[-1]-df.iloc[0])
        v=np.log(df.diff().pow(2).iloc[1:].mean())/2
        rows.append(dict(t=t,first=df.index[0].date(),last=df.index[-1].date(),n=len(df),
               **ret.to_dict(),**v.add_suffix("_risk").to_dict()))
    panel=pd.DataFrame(rows).set_index("t")
    out(panel.reset_index(),"r722/outcomes.csv")
    v=z.loc["1999-09":"2026-09"].diff().dropna()
    totals=[]
    for group,w in [("all",v),("early",v.loc[:"2015-01"]),("later",v.loc["2015-02":])]:
        for k in fx:
            totals.append(dict(group=group,key=k,n=len(w),share=w[k].cov(w.USD4)/(4*w.USD4.var()),
                    same=(w[k]*w.USD4>0).mean()))
    out(pd.DataFrame(totals),"r726/weights.csv")
    return x.groupby(x.index.to_period("M")).mean()
def panel():
    a=h10()
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    ref=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    fields=list(cols.values())+["INDPRO","CPIAUCSL","GS10","TB3MS","BAA","AAA","FEDFUNDS"]
    rows=[];audit=[]
    for t in clock:
        v=t-1
        if v not in pages:continue
        x,r=monthly(v,pages[v],fields)
        assert r["sha256"]==ref.loc[str(v)]
        z=x.reindex(index=pd.period_range(t-14,t-2,freq="M"),columns=fields)
        now=z.iloc[-1];past=z.iloc[-4]
        w=z[list(cols.values())].rename(columns={v:k for k,v in cols.items()})
        assert (w.gt(0)|w.isna()).all().all()
        for k in fx:
            diff=10000*np.log(w[k].iloc[-1]/a.at[t-2,k])
            audit.append(dict(t=t,mode=r["mode"],fx=k,diff_log_bp=diff))
        d=np.log(w).mul(side,axis=1)
        d["USD4"]=d.mean(axis=1,skipna=False)
        row=dict(t=t,ip=100*np.log(now.INDPRO/past.INDPRO),infl=100*np.log(now.CPIAUCSL/past.CPIAUCSL),
            m=round(now.FEDFUNDS-past.FEDFUNDS,9),c=round(now.BAA-now.AAA-past.BAA+past.AAA,9),
            slope=now.GS10-now.TB3MS,spread=now.BAA-now.AAA)
        for h in [3,12]:
            dx=d.diff().iloc[-h:]
            row.update((100*(d.iloc[-1]-d.iloc[-h-1])).add_suffix(str(h)).to_dict())
            row.update((.5*np.log(dx.pow(2).mean(skipna=False))).add_suffix("risk"+str(h)).to_dict())
        rows.append(row)
    rev=pd.DataFrame(audit)
    out(rev,"r722/quote.csv")
    print(rev.groupby(["mode","fx"]).diff_log_bp.agg(["count",lambda x:x.abs().median(),lambda x:x.abs().max()]))
    x=pd.DataFrame(rows).set_index("t").reindex(clock).replace([np.inf,-np.inf],np.nan)
    out(x.reset_index(names="t"),".local/fx722.csv")
if __name__=="__main__":panel()
