"""Contemporaneous vintage changes vs report arrivals. No market or trading logic."""
from house643 import read,regime,base,keys,quarters,change,pd,np,out,Path
from cycle416 import load
from getspf426 import root
from update import read as load_json
import hashlib
def household():
    curves={}
    for k in keys:
        t={}
        for q in quarters:
            if (base/f"{q}-{k}.csv").exists():
                s,_=read(q,k)
                if len(s) and (q-s.index.max()).n in (1,2):t[q]=s
        curves[k]=t
    return curves
def rate_bridge(curves):
    rows=[]
    for k,t in curves.items():
        for q in t:
            if q-1 not in t:continue
            old,new=t[q-1],t[q]
            for clock,i,j in [("latest",old.index.max(),new.index.max()),("fixed",q-3,q-2)]:
                if i>j or any(not present for present in (i in old,i in new,j in new)):continue
                row=dict(key=k,origin=q,clock=clock,regime=regime(q),switch=regime(q)!=regime(q-1),
                      old_end=i,end=j,months=3*(j-i).n,apparent=new[j]-old[i],move=new[j]-new[i],revision=new[i]-old[i])
                assert abs(row["move"]+row["revision"]-row["apparent"])<1e-10
                rows.append(row)
    out(pd.DataFrame(rows),"r651/bridge.csv")
def quarterly_m2():
    file=root/"m2QvMd.xlsx"
    assert hashlib.sha256(file.read_bytes()).hexdigest()==load_json("r550/inputs.json")[file.name]
    s=pd.read_excel(file,index_col=0)
    s.index=pd.PeriodIndex(s.index.str.replace(":","-"),freq="M")
    s.columns=pd.period_range("1965Q4","2026Q4",freq="Q")
    x=s[s.index.month%3==0].copy()
    x.index=x.index.asfreq("Q")
    return x
def annual(t,q,kind):
    s=t.reindex(pd.period_range(q-4,q,freq="Q"))
    if pd.isna(s.iloc[0]) or pd.isna(s.iloc[-1]):return np.nan
    if kind=="D":return s.iloc[-1]-s.iloc[0]
    return 100*np.log(s.iloc[-1]/s.iloc[0])
def sign(x):
    if not np.isfinite(x):return np.nan
    return int(np.sign(x)) if abs(x)>=1e-9 else 0
def measure(curves):
    growth,price=load()
    money=quarterly_m2()
    latest=pd.Period("2026Q3")
    sources=dict(G=growth,P=price,M=money,D=curves["TDSP"])
    rows=[]
    for key,versions in sources.items():
        final=read(latest,"TDSP",True)[0] if key=="D" else versions[latest]
        for lag in ([2] if key=="D" else [1,2]):
            for q in pd.period_range("1971Q2",latest,freq="Q"):
                if q not in versions or q-1 not in versions:continue
                start=q-lag-1;end=q-lag
                a,b=versions[q-1],versions[q]
                old=annual(a,start,key)
                restated=annual(b,start,key)
                new=annual(b,end,key)
                if not np.isfinite([old,restated,new]).all():continue
                later=annual(final,end,key)
                updated_change=later-annual(final,start,key)
                next_change=np.nan
                if q+1 in versions and q+1<=latest:
                    next_change=annual(versions[q+1],end,key)-annual(versions[q+1],start,key)
                rec=dict(key=key,lag=lag,q=q,through=end,regime=regime(q) if key=="D" else "whole",
                         previous=old,restated=restated,current=new,move=new-restated,revision=restated-old,apparent=new-old,
                         updated=later,updated_change=updated_change,next_change=next_change,
                         arrival_flip=sign(new-old)*sign(new-restated)<0,
                         final_flip=sign(updated_change)*sign(new-restated)<0 if np.isfinite(updated_change) else None,
                         next_flip=sign(next_change)*sign(new-restated)<0 if np.isfinite(next_change) else None)
                assert abs(rec["apparent"]-rec["revision"]-rec["move"])<1e-10
                rows.append(rec)
    f=pd.DataFrame(rows)
    out(f,"r652/pair.csv")
    groups=[];latest_rows=[]
    for (k,l,v),x in f.groupby(["key","lag","regime"]):
        total=x.revision.abs().sum()
        groups.append(dict(key=k,lag=l,period=v,n=len(x),years=x.q.dt.year.nunique(),
            arrival_flip=x.arrival_flip.sum(),next_pairs=x.next_flip.count(),next_flip=x.next_flip.sum(),
            final_pairs=x.final_flip.count(),final_flip=x.final_flip.sum(),
            median_abs_revision=x.revision.abs().median(),top2_share=x.revision.abs().nlargest(2).sum()/total if total else None,
            largest=x.q.loc[x.revision.abs().idxmax()]))
        latest_rows.append(x.iloc[-1].to_dict())
    out(pd.DataFrame(groups),"r653/summary.csv")
    out(pd.DataFrame(latest_rows),"r654/latest.csv")
    aligned=f[f.lag==2].pivot(index="q",columns="key",values=["move","apparent"]).dropna()
    summary=[]
    for mode,g in aligned.groupby([regime(q) for q in aligned.index]):
        for label in ["move","apparent"]:
            signs=np.sign(g[label].round(9))
            for k in ["G","P","M"]:
                v=signs[k]*signs.D
                summary.append(dict(method=mode,basis=label,key=k,n=len(v),same=(v>0).sum(),
                       opposite=(v<0).sum(),zero=(v==0).sum(),
                       status="BLOCKED" if len(g)<80 else "DESCRIPTIVE"))
    out(pd.DataFrame(summary),"r655/overlap.csv")
if __name__=="__main__":
    curves=household()
    rate_bridge(curves);measure(curves)
