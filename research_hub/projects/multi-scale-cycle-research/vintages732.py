"""US-Z1-VINTAGES 1.0. Quarter-end availability, amounts in billions, within-release rates."""
from get722 import pd,url,series,root,file
from components655 import quarterly_m2,annual,load
from turn422 import out,np,Path,hashlib,frames
from update import read,put
from md432 import build
qend=pd.Period("2026Q3")
quarters=pd.period_range("1999Q1",qend,freq="Q")
label={"CMDEBT":"HH","BCNSDODNS":"Corp"}
first={"CMDEBT":pd.Period("1999Q2"),"BCNSDODNS":pd.Period("2010Q2")}
def regime(q):
    return "millions" if q>=pd.Period("2026Q1") else "renamed" if q>=pd.Period("2019Q1") else "instruments"
def inputs():
    cache=root/"progress.csv"
    registry=Path("r728/registry.csv")
    if registry.exists():
        r=pd.read_csv(registry)
    else:r=pd.read_csv(cache)
    assert len(r)==2*len(quarters) and not r.duplicated(["quarter","key"]).any()
    status=r.set_index(["quarter","key"]).response.to_dict()
    rows=[];curves={k:{} for k in series}
    for q in quarters:
        for k in series:
            p=file(q,k)
            state=str(status[str(q),k])
            initial=state
            if registry.exists():
                initial=r.loc[(r.quarter==str(q))&(r.key==k),"initial"].iloc[0]
            elif p.exists() and state!="ok":
                state="ok"
            meta=dict(quarter=q,key=k,url=url(q,k),initial=initial,response=state,regime=regime(q),status="NO_FILE")
            if state=="ok":
                assert p.exists()
                text=p.read_bytes()
                meta["sha256"]=hashlib.sha256(text).hexdigest()
                raw=pd.read_csv(p,index_col=0,parse_dates=[0])
                assert list(raw)==[k+"_"+q.end_time.strftime("%Y%m%d")]
                raw.index=raw.index.to_period("Q")
                assert raw.index.is_monotonic_increasing and raw.index.is_unique
                x=raw.iloc[:,0].dropna()
                if len(x):
                    t=x.index.max()
                    meta.update(n=len(x),start=x.index.min(),end=t,delay=q.ordinal-t.ordinal)
                    if q<first[k] or t>=q or x.index.min()<q-8 or x.min()<=0:
                        meta["status"]="QUARANTINE"
                    elif t<q-2:meta["status"]="STALE"
                    else:
                        meta["status"]="OK"
                        v=x/(1000 if regime(q)=="millions" else 1)
                        assert 1000<v.iloc[-1]<50000,(q,k,v.iloc[-1])
                        curves[k][q]=v
                else:meta["status"]="EMPTY"
            rows.append(meta)
    f=pd.DataFrame(rows)
    if registry.exists():
        assert r.sha256.fillna("").tolist()==f.sha256.fillna("").tolist()
        assert r.status.tolist()==f.status.tolist()
    out(f,registry)
    out(f.groupby(["key","status","regime"],dropna=False).size().rename("n").reset_index(),"r728/summary.csv")
    print(f.groupby(["key","status"]).size())
    return curves
def measures(curves):
    rows=[]
    for k,t in curves.items():
        for q,v in t.items():
            for lag in [1,2]:
                j=q-lag
                s=v.reindex(pd.period_range(j-5,j,freq="Q"))
                if s.isna().any():continue
                now=annual(v,j,k)
                before=annual(v,j-1,k)
                prior=annual(t[q-1],j-1,k) if q-1 in t else np.nan
                move=now-before
                old=prior
                entry=dict(q=q,k=label[k],lag=lag,end=j,rate=now,move=move,prior=prior,
                    same_before=before,revision=before-old,arrival=now-old,level=v[j],
                    shift=regime(q)!=regime(q-1),period=regime(q))
                if np.isfinite(prior):
                    assert abs(entry["arrival"]-entry["revision"]-move)<1e-9
                    entry["opposite"]=int(move*(now-prior)<0)
                rows.append(entry)
    g=pd.DataFrame(rows)
    out(g,"r729/growth.csv")
    summaries=[];decomp=[]
    for (key,lag),w in g.groupby(["k","lag"]):
        for k in ["rate","move"]:
            seq=w.set_index("q")[k].reindex(quarters)
            for sign in [-1,1]:
                hit=np.sign(seq)==sign
                summaries.append(dict(key=key,lag=lag,measure=k,sign=sign,n=seq.count(),support=hit.sum(),
                       runs=(hit&~hit.shift(fill_value=False)).sum(),years=seq[hit].index.year.nunique()))
        d=w.dropna(subset=["prior"])
        for name,h in [("all",d),("stable",d[~d["shift"]]),("change",d[d["shift"]])]:
            decomp.append(dict(k=key,lag=lag,period=name,n=len(h),opposite=h.opposite.sum(),med_abs=h.revision.abs().median(),
                           largest=h.revision.abs().max(),peak=h.loc[h.revision.abs().idxmax(),"q"] if len(h) else None))
    out(pd.DataFrame(summaries),"r729/support.csv")
    out(pd.DataFrame(decomp),"r730/change.csv")
    out(g[g["shift"]],"r730/breaks.csv")
    return g
def aligned(g):
    growth,prices=load()
    money=quarterly_m2()
    rows=[]
    for v in g.itertuples():
        row=dict(key=v.k,q=v.q,end=v.end,delay=v.lag,credit=v.rate,credit_move=v.move)
        for k,x in [("G",growth),("P",prices),("M2",money)]:
            val=annual(x[v.q],v.end,k)
            row[k]=val
            row[k+"_move"]=val-annual(x[v.q],v.end-1,k)
        nom=row["G"]+row["P"]
        diff=row["G_move"]+row["P_move"]
        row.update(nominal=nom,relative=v.rate-nom,relative_move=v.move-diff,nominal_move=diff)
        rows.append(row)
    df=pd.DataFrame(rows)
    out(df,"r731/within.csv")
    out(df[df.q==qend],"r735/common.csv")
    pack=[]
    for (k,lag),w in df.groupby(["key","delay"]):
        t=w.dropna(subset=["nominal_move","relative_move"])
        pack.append(dict(key=k,lag=lag,n=len(t),slower=(t.credit_move<0).sum(),below=(t.relative<0).sum(),
            opposite=(t.credit_move*t.relative_move<0).sum(),nominal_bigger=(t.nominal_move.abs()>t.credit_move.abs()).sum(),
            denominator_only=((t.credit_move<=0)&(t.relative_move>0)).sum()))
    out(pd.DataFrame(pack),"r731/summary.csv")
    return df
def split(g):
    return g[g.lag==2].pivot(index="q",columns="k",values=["rate","move"]).reindex(quarters)
def compare(g,df):
    m=build()[["m","c","slope"]].join(frames()[0][["supply","demand"]],how="outer")
    dsr=pd.read_csv("r639/changes.csv",index_col="q")
    dsr.index=pd.PeriodIndex(dsr.index,freq="Q")
    m["service"]=dsr.TDSP_lag.where(dsr.method=="old")
    m=m.reindex(quarters)
    for k in label.values():m[k]=split(g)["move"][k]
    rows=[]
    for k in label.values():
        data=m.copy()
        data["M2"]=df[(df.key==k)&(df.delay==2)].set_index("q").M2_move
        for j in list(m.columns)+["M2"]:
            if j==k:continue
            a=data[[k,j]].dropna()
            sign=a[k]*a[j]
            rows.append(dict(key=k,other=j,n=len(a),first=a.index.min(),last=a.index.max(),
                same=(sign>0).sum(),opposite=(sign<0).sum(),zero=(sign==0).sum(),rank=a[k].rank().corr(a[j].rank())))
    out(pd.DataFrame(rows),"r732/directions.csv")
if __name__=="__main__":
    g=measures(inputs())
    compare(g,aligned(g))
