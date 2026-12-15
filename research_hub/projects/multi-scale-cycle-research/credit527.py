"""Validate sparse credit turns; current Moody's archive is for falsification only."""
from opportunity525 import inputs,confirm,bands,opportunity,market,pd,np,out,Path
from update import put,read
from get526 import cache,url
from yoy490 import table
import hashlib
def price_rows(x,states,events):
    z=market().reindex(x.index)
    rows=[]
    seq=states["C"]
    for source in ["C-","C+"]:
        for t in events[source]:
            if t+5>=len(x):continue
            for k in ["market","Chips","market_rms"]:
                v=z[k].to_numpy()
                if not np.isfinite(v[t]):continue
                b=[i for i in range(t-5) if np.isfinite(v[i])]
                a=[i for i in b if i>=1 and seq[i-1]==seq[i]==seq[t-1] and np.isfinite(x.C.iloc[i])]
                separate=[]
                for j in b:
                    if not separate or j>=separate[-1]+3:separate.append(j)
                no_tech=[j for j in a if (x.index[j]+3).year<2000 or x.index[j].year>2002]
                row=dict(source=source,origin=x.index[t],asset=k,y=v[t])
                for label,ix in zip(["a","b","c","d","no_tech"],[a,b,b[-60:],separate,no_tech]):
                    assert not ix or ix[-1]+5<t
                    row["n_"+label]=len(ix)
                    row[label]=float(np.mean(v[ix])) if len(ix)>=(6 if label=="d" else 12) else None
                rows.append(row)
    return pd.DataFrame(rows)
def stats(z):
    rows=[]
    for (s,k),a in z.groupby(["source","asset"]):
        for c in ["a","b","c","d","no_tech"]:
            g=a.dropna(subset=[c])
            if g.empty:continue
            diff=g.y-g[c]
            clean=~(((g.origin+3).dt.year>=2008)&(g.origin.dt.year<=2009)|((g.origin+3).dt.year>=2020)&(g.origin.dt.year<=2021))
            good=diff if k!="market_rms" else -diff
            mask=~diff.index.isin(good.nlargest(2).index)
            end=-1;sep=0
            for t in sorted(g.origin):
                if t.ordinal>=end:sep+=1;end=t.ordinal+3
            rows.append(dict(source=s,asset=k,comparison=c,n=len(g),separated=sep,years=g.origin.dt.year.nunique(),
                  actual=g.y.mean(),base=g[c].mean(),absolute_positive=g.y.gt(0).sum(),positive=diff.gt(0).sum(),
                  mean=diff.mean(),median=diff.median(),trim=diff[mask].mean(),no_crises=diff[clean].mean(),
                  status="BLOCKED" if sep<30 or g.origin.dt.year.nunique()<10 else "DESCRIPTIVE"))
    return pd.DataFrame(rows)
def industrial(x,st,e):
    a=pd.DataFrame(opportunity(x,st,e,"C-","I+"))
    return a[a.at_risk][["origin","event","n_control","prior"]].rename(columns={"event":"y","n_control":"n"})
def archive():
    meta={}
    series={}
    for k in ["BAA","AAA"]:
        p=cache(k)
        a=pd.read_csv(p,index_col=0,parse_dates=[0])[k]
        a.index=a.index.to_period("M")
        assert a.index.equals(pd.period_range("1919-01","2026-11",freq="M"))
        series[k]=a
        meta[k]=dict(source=url(k),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    file=Path("r527/inputs.json")
    file.parent.mkdir(exist_ok=True)
    if file.exists():assert read(file)==meta
    else:put(file,meta)
    c=(series["BAA"]-series["AAA"]).diff(3).shift(2).round(9)
    a,checks=table("ipt")
    assert checks==read("r485/inputs.json")["ipt"]
    ip=a.recent.shift(1)
    older=pd.DataFrame(dict(C=c,I=ip)).loc["1963-07":"1999-08"]
    return older,c
def run():
    x=inputs()
    st,e=confirm(x,bands)
    a=industrial(x,st,e)
    z=price_rows(x,st,e)
    for name,item in [("r526a",a),("r526",z)]:
        item.to_csv(f".local/{name}.csv",index=False,lineterminator="\n")
    details=stats(z)
    out(details,"r526/controls.csv")
    put("r526/results.json",dict(n=len(z),industry=len(a),industry_hits=int(a.y.sum()),prior=a.prior.mean(),
              status="BLOCKED",maximum_events=int(details.separated.max())))
    y,c=archive()
    old=confirm(y,bands)
    aa=industrial(y,*old)
    zz=price_rows(y,*old)
    out(stats(zz),"r527/controls.csv")
    out(aa,"r527/industrial.csv")
    historical=x.C.dropna()
    delta=(historical-c.loc[historical.index]).abs()
    put("r527/audit.json",dict(first=str(y.index.min()),last=str(y.index.max()),n=len(historical),
        differences=int(delta.gt(1e-9).sum()),max_bp=100*float(delta.max()),credit_narrow=len(old[1]["C-"]),
        credit_wide=len(old[1]["C+"]),weak_origins=len(aa),industrial_turns=int(aa.y.sum())))
    print(a.to_string(index=False))
    print(aa.to_string(index=False))
    for v in [details,stats(zz)]:
        print(v[(v.source=="C-")&(v.comparison.isin(["a","b","c"]))][["asset","comparison","n","actual","base","positive","mean","trim"]].round(3).to_string(index=False))
if __name__=="__main__":run()
