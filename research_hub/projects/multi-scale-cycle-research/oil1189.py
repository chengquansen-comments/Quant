"""OIL-ATTRIBUTION 1.0. Exposure by monthly endpoint, each origin has only dated controls."""
from terms1185 import pd,np,out,decompose,parts
from long978 import prices
from pathlib import Path
import gzip
def panel():
    stocks,rates=prices()
    x=stocks[0].copy()
    x["Oil_rel"]=x.Oil-x.Market
    issue=[]
    for name in ["Market","Oil_rel","Chips_rel","Banks_rel","DGS10"]:
        p=rates[0][name] if name=="DGS10" else x[name]
        last=p.groupby(p.index.to_period("M")).last()
        stamp=pd.Series(p.index,index=p.index.to_period("M")).groupby(level=0).last()
        for t in pd.period_range("1999-09","2026-11",freq="M"):
            if t>last.index[-1]:continue
            state=t-4
            history=p[(p.index>stamp[state-3])&(p.index<=stamp[state])]
            daily=p.diff().loc[history.index]
            rv=np.log(np.sqrt((daily**2).mean()))
            for h in [1,3,6,12]:
                j=t+h
                if j>last.index[-1]:continue
                mature=j.end_time.normalize()+pd.Timedelta(days=94)
                if mature>pd.Timestamp("2026-12-15"):continue
                issue.append(dict(origin=t,asset=name,h=h,control=stamp[state],from_close=stamp[t],
                    through=stamp[j],final=j,mature=mature.to_period("M"),due=mature,y=last[j]-last[t],
                    recent=last[state]-last[state-3],prior=rv,hold=0.))
    f=pd.DataFrame(issue)
    out(f,"r1186/labels.csv")
    a=pd.read_csv("r1177/inputs.csv").query("mode=='real'")
    a.origin=pd.PeriodIndex(a.origin,freq="M")
    return f.merge(a,on="origin")
def run():
    d=panel()
    controls=list("IPMC")+["spread","slope","rms"]
    z=pd.concat([decompose(g,k,controls) for (k,h,w),g in d.groupby(["asset","h","window"])],ignore_index=True)
    loc=Path("r1187/paths.csv.gz")
    loc.parent.mkdir(exist_ok=True)
    loc.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(parts(z),"r1187/attribution.csv")
    stats=[];clusters=[]
    for (k,h,w),g in z.groupby(["asset","h","window"]):
        meta=dict(asset=k,h=h,window=w)
        years=g.origin.dt.year;last=g.mature.dt.year
        entry=g["first"]
        supported=len(g)>=60 and years.nunique()>=8 and g.separate.sum()>=20 and min(g.episode.nunique(),g.rest.nunique())>=10
        info=dict(n=len(g),runs=g.episode.nunique(),entries=entry.sum(),independent=g.separate.sum(),supported=supported)
        ok=True
        for power in [2,1]:
            e=g[["U","hold","S","Sx","C","Cx"]].sub(g.y,axis=0).abs().pow(power)
            avg=e.mean()
            suffix="" if power==2 else "_mae"
            info.update({name+suffix:r for name,r in avg.items()})
            for b in ["S","C"]:
                change=e[b]-e[b+"x"]
                best=change.groupby(g.episode).sum().nlargest(2).index
                def gain(m):
                    den=e.loc[m,b].sum()
                    return change[m].sum()/den if den>0 else np.nan
                tests=dict(gain=1-avg[b+"x"]/avg[b],drop=gain(~g.episode.isin(best)),separate=gain(g.separate),
                    clean=gain((years>2021)|(last<2020)),annual=min(gain((years>y)|(last<y)) for y in range(years.min(),last.max()+1)),
                    first=gain(entry),positive=gain(g.shock.gt(0)))
                info.update({b+"_"+q+suffix:l for q,l in tests.items()})
                ok &= avg[b+"x"]<min(avg.U,avg.hold) and min(tests.values())>0 and (power==1 or tests["gain"]>=.01)
        stats.append(dict(**meta,**info,stable=bool(ok)))
        for tag,x in g.groupby("kind"):
            clusters.append(dict(**meta,kind=tag,n=len(x),mean=x.y.mean(),median=x.y.median(),years=x.origin.dt.year.nunique(),positive=sum(x.y>0)))
    s=pd.DataFrame(stats)
    out(s,"r1188/metrics.csv")
    out(pd.DataFrame(clusters),"r1189/groups.csv")
    score=[]
    for (k,h),v in s.groupby(["asset","h"]):
        main=v[v.window.eq(36)].iloc[0]
        stable=bool(main.stable and (v[["C_gain","S_gain"]]>0).all().all())
        score.append(dict(id=f"OIL-ASSET-{k}-{h}",asset=k,h=h,n=main.n,runs=main.runs,entries=main.entries,independent=main.independent,
                     skill=main.C_gain,S_gain=main.S_gain,pass_screen=main.supported and stable,
                     outcome="BLOCKED" if not main.supported else "EXPLORATORY" if stable else "REJECTED"))
    t=pd.DataFrame(score)
    out(t,"r1188/scores.csv")
    print(len(z),t.outcome.value_counts(),t[t.pass_screen])
if __name__=="__main__":run()
