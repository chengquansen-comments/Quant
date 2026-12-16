"""OIL-HIGH 1.0. Independent episode support and full span omissions."""
from oil1178 import pd,np,out
def run():
    a=pd.read_csv("r1180/paths.csv.gz")
    a.origin=pd.PeriodIndex(a.origin,freq="M");a.mature=pd.PeriodIndex(a.mature,freq="M")
    stats=[];segments=[]
    keys=["asset","h","window","mode"]
    for k,d in a.groupby(keys):
        t=dict(zip(keys,k))
        n=len(d);years=d.origin.dt.year;end=d.mature.dt.year
        episodes=d.episode.nunique();calm=d.rest.nunique()
        support=(n>=60 and years.nunique()>=8 and d.separate.sum()>=20 and min(episodes,calm)>=10)
        info=dict(n=n,runs=episodes,rest=calm,years=years.nunique(),independent=d.separate.sum(),supported=support)
        ok=True
        for power in [2,1]:
            suffix="" if power==2 else "_abs"
            loss=d[["S","C","Sx","Cx","U","hold"]].sub(d.y,axis=0).abs().pow(power)
            values=loss.mean()
            info.update({name+suffix:v for name,v in values.items()})
            for name in ["S","C"]:
                delta=loss[name]-loss[name+"x"]
                def score(mask):
                    den=loss.loc[mask,name].sum()
                    return delta[mask].sum()/den if den else np.nan
                effects=delta.groupby(d.episode).sum()
                largest=effects.nlargest(2).index
                drop=~d.episode.isin(largest)
                # Also remove every observation whose full result interval overlaps those two episodes.
                strict=drop.copy()
                for value in largest:
                    v=d[d.episode==value]
                    strict&=(d.origin>v.mature.max())|(d.mature<v.origin.min())
                diag=dict(gain=1-values[name+"x"]/values[name],drop=score(drop),intersect=score(strict),
                       clean=score((years>2021)|(end<2020)),separate=score(d.separate),
                       annual=min(score((years>v)|(end<v)) for v in range(years.min(),end.max()+1)))
                info.update({name+"_"+field+suffix:val for field,val in diag.items()})
                ok &= values[name+"x"]<min(values.U,values.hold) and (power==1 or diag["gain"]>=.01) and all(v>0 for v in diag.values())
            if power==2:
                for label,v in [("entry",d[d["first"]]),("not_entry",d[~d["first"]]),("rising_without",d[(d.shock==0)&(d.change3>0)]),
                    ("active",d[d.shock>0]),("published",d[d.source.eq("published")]),("older",d[d.source.eq("historical")])]:
                    if not len(v):continue
                    avg=loss.loc[v.index].mean()
                    segments.append(dict(**t,segment=label,n=len(v),episodes=v.episode.nunique(),years=v.origin.dt.year.nunique(),mean=v.y.mean(),
                          median=v.y.median(),S_gain=1-avg.Sx/avg.S,C_gain=1-avg.Cx/avg.C,**avg.to_dict()))
        stats.append(dict(**t,**info,stable=bool(ok)))
    z=pd.DataFrame(stats)
    out(z,"r1182/metrics.csv")
    out(pd.DataFrame(segments),"r1183/segments.csv")
    rows=[]
    for (k,h),v in z[z["mode"]=="real"].groupby(["asset","h"]):
        primary=v[v.window==36].iloc[0]
        checks=(v[["C_gain","S_gain"]]>0).all().all()
        ok=bool(primary.supported and primary.stable and checks)
        rows.append(dict(id=f"OIL-HIGH-{k}-{h}",asset=k,h=h,n=primary.n,distinct=primary.runs,independent=primary.independent,
                    skill=primary.C_gain,S_gain=primary.S_gain,neighbors=checks,pass_screen=ok,
                    outcome="BLOCKED" if not primary.supported else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(rows)
    out(s,"r1182/scores.csv")
    print(s.round(3).to_string(index=False))
if __name__=="__main__":run()
