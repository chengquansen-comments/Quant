"""US-CPI-BENCHMARK 1.0. Federal Reserve Bank of Cleveland monthly nowcasts (CC BY 4.0)."""
from turn422 import pd,np,out,hashlib,Path,corr
from update import read
from now367 import pointdates
def external():
    p=Path(".local/month367.json")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==read("r367/input.json")["sha256"]
    charts={pd.Period(z["chart"]["subcaption"],freq="M"):z for z in read(p)}
    calendar=pd.read_csv("r838/calendar.csv",index_col="economic",parse_dates=["day"])
    calendar.index=pd.PeriodIndex(calendar.index,freq="M")
    labels=pd.read_csv("r824/first.csv")
    q=labels.pivot(index="observation",columns="k",values="first_monthly")
    q.index=pd.PeriodIndex(q.index,freq="M")
    rows=[]
    for t,record in calendar.iterrows():
        day=record.day
        z,_=pointdates(charts[t],t)
        entry=dict(t=t,day=day,matched=False,reason="unavailable")
        official=z.dropna(subset=["y","z"])
        if str(t)=="2025-11":
            entry["reason"]="cross_month"
        elif len(official)==1 and official.index[0]==day and t in q.index:
            df=z.dropna(subset=["c","b"])
            month=t.end_time.normalize()
            a=df.loc[month-pd.Timedelta(days=6):month]
            late=df.loc[day-pd.Timedelta(days=7):day-pd.Timedelta(days=1)]
            if len(a) and len(late):
                entry.update(reason="ok",matched=True,end_date=a.index[-1],late_date=late.index[-1])
                assert entry["end_date"]<=month<day and entry["late_date"]<day
                for key,column,target in [("headline","c","y"),("core","b","z")]:
                    entry[key+"_end"]=100*np.log1p(a.iloc[-1][column]/100)
                    entry[key+"_late"]=100*np.log1p(late.iloc[-1][column]/100)
                    entry[key+"_gap"]=100*np.log1p(official.iloc[0][target]/100)-q.at[t,key]
        rows.append(entry)
    f=pd.DataFrame(rows).set_index("t")
    out(f.reset_index(),"r846/clock.csv")
    return f[f.matched]
def cases():
    f=external()
    results={}
    for key,i in [("headline",825),("core",827)]:
        x=pd.read_csv(f"r{i}/predictions.csv",index_col="origin").query("lead==0")
        x.index=pd.PeriodIndex(x.index,freq="M")
        d=x.join(f,how="inner")
        d["end"]=d[key+"_end"];d["late"]=d[key+"_late"]
        d["other"]=d["core_end" if key=="headline" else "headline_end"]
        results[key]=d
    same=results["headline"].index.intersection(results["core"].index)
    joined=[]
    for k,w in results.items():
        joined.append(w.loc[same].reset_index(names="origin"))
    z=pd.concat(joined,ignore_index=True)
    out(z,"r846/matched.csv")
    return z
def run():
    z=cases()
    rows=[];groups=[]
    for k,w in z.groupby("series"):
        a=w.set_index("origin")
        for period,g in [("all",a),("pre",a.loc[:"2018-04"]),("post",a.loc["2018-07":])]:
            for name in ["S","C","Sx","Cx","solo","end","late"]:
                delta=g.y-g[name]
                loss=(g.y-g.end)**2
                def ratio(d):return 1-delta[d].pow(2).sum()/loss[d].sum()
                rows.append(dict(key=k,sample=period,model=name,n=len(g),first=g.index.min(),last=g.index.max(),
                    mse=delta.pow(2).mean(),mae=delta.abs().mean(),bias=delta.mean(),
                    over_end=ratio(delta.notna()),worst_point=min(ratio(g.index!=t) for t in g.index),
                    worst_year=min(ratio(g.index.year!=y) for y in g.index.year.unique())))
        for name in ["Sx","Cx","solo"]:
            v=a.assign(error=a.y-a.end,revision=a[name]-a.end)
            d=v[["revision","error","end","hold"]].round(9)
            groups.append(dict(key=k,model=name,n=len(a),corr=v[name].rank().corr(v.end.rank()),gap=v.revision.abs().mean(),
                 same=(v.revision*v.error>0).sum(),closer=(abs(v.y-v[name])<abs(v.error)).sum(),
                 rank=corr(d,0),partial=corr(d,1),after=(v.y-v[name]).rank().corr(v.revision.rank())))
    out(pd.DataFrame(rows),"r847/performance.csv")
    out(pd.DataFrame(groups),"r848/overlap.csv")
if __name__=="__main__":run()
