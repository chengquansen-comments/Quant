"""Compare ALFRED end-quarter editions with earlier FRED-MD and count changes on identical months."""
from get418 import base
from md432 import monthly,archives,pd,np,out,hashlib,Path
ks=["AAA","BAA","GS10","FEDFUNDS"]
def vintage(q,k):
    path=base/f"{q}-{k}.csv"
    raw=path.read_bytes()
    a=pd.read_csv(path,index_col=0,parse_dates=[0])
    assert list(a)==[k+"_"+q.end_time.strftime("%Y%m%d")]
    x=a.iloc[:,0].dropna()
    assert x.index.day.min()==x.index.day.max()==1
    x.index=x.index.to_period("M")
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max()<q.asfreq("M")+1
    assert x.index.min()>=(q-2).asfreq("M","start")
    return x,dict(q=q,key=k,sha256=hashlib.sha256(raw).hexdigest(),n=len(x),end=x.index.max())
def panel():
    pages=archives()
    index=[];diffs=[];rows=[]
    for q in pd.period_range("2000Q1","2026Q3",freq="Q"):
        levels={}
        for k in ks:
            levels[k],row=vintage(q,k)
            index.append(row)
        df=pd.DataFrame(levels)
        t=q.asfreq("M")
        # Month immediately before quarter end.
        y=df.reindex([t-4,t-1])
        if not y.isna().any().any():
            a,b=y.iloc[0],y.iloc[1]
            rows.append(dict(q=q,level_m=b.FEDFUNDS,level_c=b.BAA-b.AAA,
                m=b.FEDFUNDS-a.FEDFUNDS,c=b.BAA-b.AAA-a.BAA+a.AAA,long=b.GS10-a.GS10))
        if t-1 not in pages:continue
        old,r=monthly(t-1,pages[t-1])
        z=old.reindex([t-5,t-2])
        reply=df.reindex(z.index)
        for k in ks+["credit"]:
            val=lambda f:f[k] if k!="credit" else f.BAA-f.AAA
            raw=val(z);new=val(reply)
            if raw.isna().any() or new.isna().any():continue
            g,h=round(raw.iloc[-1]-raw.iloc[0],9),round(new.iloc[-1]-new.iloc[0],9)
            change=(new-raw).abs()
            diffs.append(dict(q=q,mode=r["mode"],series=k,n_diff=int((change>1e-8).sum()),
                  peak_bp=100*change.max(),slope_change_bp=(h-g)*100,opposite=int(g*h<0),touch_zero=int((g==0)!=(h==0))))
    p=Path("r463/index.csv")
    if p.exists():assert pd.read_csv(p).sha256.tolist()==[v["sha256"] for v in index]
    out(pd.DataFrame(index),p)
    a=pd.DataFrame(diffs)
    ag=a.groupby(["mode","series"]).agg(n=("q","size"),mismatch=("n_diff","sum"),peak_bp=("peak_bp","max"),
        changed=("slope_change_bp",lambda x:(x.abs()>1e-7).sum()),reversed=("opposite","sum"),zero=("touch_zero","sum")).reset_index()
    out(ag,"r463/comparison.csv")
    return pd.DataFrame(rows).set_index("q").round(9)
if __name__=="__main__":
    x=panel()
    print(len(x),pd.period_range("2000Q1","2026Q3",freq="Q").difference(x.index))
    print(pd.read_csv("r463/comparison.csv").round(3).to_string(index=False))
