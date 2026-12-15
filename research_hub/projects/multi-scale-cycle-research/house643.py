"""US-DEBT-VINTAGE v1.0. Separate old and new DSR clocks before analysis."""
from get637 import base,pd
import numpy as np
from turn422 import Path,hashlib,out,json,corr
from update import put
from money557 import quarterly
from component591 import load
from md432 import build
from long436 import monthly
from getspf426 import root
from collections import Counter
quarters=pd.period_range("2004Q1","2026Q3",freq="Q")
keys=["TDSP","MDSP","CDSP"]
new=pd.Period("2024Q3")
def read(q,k,latest=False):
    p=base/f"{k}-latest.csv" if latest else base/f"{q}-{k}.csv"
    f=pd.read_csv(p,index_col=0,parse_dates=[0])
    assert list(f)==[k+"_"+q.end_time.strftime("%Y%m%d")]
    s=f.iloc[:,0].dropna()
    assert s.index.is_monotonic_increasing and s.index.is_unique and s.index.is_quarter_start.all()
    s.index=s.index.to_period("Q")
    assert (s.index<q).all() and s.gt(0).all()
    if not latest and (s.index<q-8).any():
        # Old discontinued CDSP vintages sometimes ignore the requested
        # range and return a series ending in 2003. Keep only as STALE.
        assert (q-s.index.max()).n>2, "unexpected older history for a currently updated series"
    return s,hashlib.sha256(p.read_bytes()).hexdigest()
def regime(q):return "old" if q<new else "new"
def change(s,t):
    return s.get(t,np.nan)-s.get(t-4,np.nan)
def bridge():
    rows=[]
    for k in keys:
        prev,_=read(new-1,k)
        post,_=read(new,k)
        for q in prev.index.intersection(post.index):
            a,b=change(prev,q),change(post,q)
            rows.append(dict(item=k,q=q,old=prev[q],next=post[q],change=post[q]-prev[q],
                annual_old=a,annual_next=b,flip=(a*b<0) if np.isfinite(a*b) else None))
    out(pd.DataFrame(rows),"r638/method.csv")
    return pd.DataFrame(rows)
def archives():
    table=[];observations=[]
    first=pd.read_csv(base/"first.csv")
    assert len(first)==3*len(quarters) and not first.duplicated(["t","key"]).any()
    locked=Path("r637/registry.csv")
    for q in quarters:
        row=dict(q=q,method=regime(q))
        fields={}
        for k in keys:
            filename=base/f"{q}-{k}.csv"
            original=first[(first.t==str(q))&first.key.eq(k)].status.iat[0]
            r=dict(q=q,series=k,first_pull=original)
            if not filename.exists():
                table.append(dict(**r,status="NO_FILE"))
                continue
            s,sha=read(q,k)
            if s.empty:
                table.append(dict(**r,status="EMPTY",sha256=sha))
                continue
            last=s.index.max()
            stale=(q-last).n>2
            table.append(dict(**r,status="STALE" if stale else "OK",sha256=sha,n=len(s),last=last,age=(q-last).n))
            if stale:continue
            fields[k]=s
            row[k+"_latest"]=change(s,last)
            row[k+"_lag"]=change(s,q-2)
            row[k+"_age"]=(q-last).n
        if len(fields)==3:
            a=pd.DataFrame(fields).dropna()
            if len(a):row["add_gap"]=abs(a.TDSP-a.MDSP-a.CDSP).max()
        observations.append(row)
    t=pd.DataFrame(table)
    if locked.exists():
        prior=pd.read_csv(locked).fillna("")
        assert t.sha256.fillna("").tolist()==prior.sha256.tolist() and t.status.tolist()==prior.status.tolist()
    out(t,locked)
    d=pd.DataFrame(observations).set_index("q")
    out(d.reset_index(),"r639/changes.csv")
    return d
def macro():
    f=quarterly().join(build()[["m","c","slope"]])
    book=root/"rcon_first_second_third.xlsx"
    raw=pd.read_excel(book,sheet_name="DATA",skiprows=4)
    raw.index=pd.PeriodIndex(raw.Date.str.replace(":",""),freq="Q")
    f["cons_target"]=100*np.log1p(raw.First/100).rolling(4).mean().shift(-4)
    con,_=load("rcon")
    f["cons_year"]=[100*np.log(con.loc[q-1,q]/con.loc[q-5,q]) for q in f.index]
    key=Path("r640/consumption.json")
    meta=dict(name=book.name,sha256=hashlib.sha256(book.read_bytes()).hexdigest())
    if key.exists():assert json.loads(key.read_bytes())==meta
    else:
        key.parent.mkdir(exist_ok=True)
        put(key,meta)
    return f
def compare(d):
    f=d.join(macro())
    f=f[(f.index+5)<=pd.Period("2026Q3")]
    rows=[];versions=[];direct=[]
    for k in keys:
        last,sha=read(quarters[-1],k,True)
        a=f.copy()
        a["latest"]=[change(last,q-2) for q in a.index]
        for label,g in a.groupby("method"):
            x=g.dropna(subset=[k+"_lag","latest"])
            versions.append(dict(method=label,item=k,n=len(x),sha256=sha,
                  annual_flip=(x[k+"_lag"]*x.latest<0).sum(),median_gap=(x[k+"_lag"]-x.latest).abs().median()))
            for name in ["g","p","cons_"]:
                variables=[k+"_lag",name+"target",name+"year","m","slope","c"]
                b=g.dropna(subset=variables)
                if len(b)<5:continue
                y=b[variables]
                raw,partial=corr(y,0),corr(y,1)
                rows.append(dict(method=label,item=k,target=name,n=len(b),years=b.index.year.nunique(),
                     first=b.index.min(),last=b.index.max(),rank=raw,partial=partial,
                     outcome="BLOCKED" if len(b)<80 or b.index.year.nunique()<20 else "DESCRIPTIVE"))
                common=b.dropna(subset=["latest"])
                if len(common)<5:continue
                z=common[variables]
                w=common[["latest"]+variables[1:]]
                direct.append(dict(method=label,item=k,target=name,n=len(z),historical=corr(z,1),latest=corr(w,1)))
    out(pd.DataFrame(rows),"r640/outcomes.csv")
    if Path("r641/editions.csv").exists():
        assert pd.read_csv("r641/editions.csv").sha256.tolist()==[r["sha256"] for r in versions]
    out(pd.DataFrame(versions),"r641/editions.csv")
    out(pd.DataFrame(direct),"r641/comparison.csv")
def cross(d):
    from turn422 import frames
    x=d.join(frames()[0][["supply","demand"]]).join(build()[["c","level_c"]])
    firm=monthly("ff49.zip")
    returns=monthly("ff5.zip")
    market=np.log1p(returns["Mkt-RF"].add(returns.RF))
    result={}
    for k in ["market","Banks","Autos","Hshld","Food"]:
        r=market if k=="market" else np.log1p(firm[k])-market
        a=r.rolling(3).sum()
        a=a[a.index.month%3==0].copy()
        a.index=a.index.asfreq("Q")
        result[k]=a
    controls=[];assets=[]
    for method,g in x.groupby("method"):
        for k in keys:
            base=g[k+"_lag"]
            for other in ["supply","demand","c"]:
                a=pd.concat([base,g[other]],axis=1).dropna()
                sign=a.iloc[:,0]*a.iloc[:,1]
                controls.append(dict(method=method,item=k,indicator=other,n=len(a),same=(sign>0).sum(),opposite=(sign<0).sum(),
                           rank=corr(a,0) if len(a)>5 else None))
        for k,r in result.items():
            s=g[g.index+2<=pd.Period("2026Q3")].copy()
            s["future"]=r.shift(-1)*100
            s["past"]=r.rolling(4).sum().shift()*100
            s=s.dropna(subset=["future","past","TDSP_lag"])
            for sign,b in s.groupby(np.sign(s.TDSP_lag)):
                assets.append(dict(method=method,item=k,side=sign,n=len(b),median=b.future.median(),
                   mean=b.future.mean(),prior=b.past.median(),positive=b.future.gt(0).sum()))
    out(pd.DataFrame(controls),"r642/overlap.csv")
    out(pd.DataFrame(assets),"r643/returns.csv")
if __name__=="__main__":
    print(bridge().groupby("item").change.agg(["min","max","median"]))
    d=archives()
    compare(d);cross(d)
