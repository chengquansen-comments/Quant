"""ACTIVITY-BREADTH 1.0. Real month ends, rolling tests and revision diagnostics."""
from turn422 import pd,np,out,ridge
from predict956 import nonoverlap
s=["level","ma3","share","better"]
c=s+["ip1","ip3","payroll","cpi","avail"]
extra=["healing"]
def predict(d,binary):
    g=d.dropna(subset=c+extra+["y"]).sort_values("release")
    y=g.y.to_numpy()
    if binary:y=(y<0).astype(float)
    n=np.searchsorted(g.mature.to_numpy(dtype="datetime64[ns]"),g.release.to_numpy(dtype="datetime64[ns]"),side="left")
    ok=n>=60
    if binary:
        pos=np.r_[0,y.cumsum()][n]
        ok &= (pos>=3)&(n-pos>=3)
    idx=np.flatnonzero(ok)
    z=g.iloc[idx][["asset","month","release","mature","start","end","h","delay","denom","repeat","healing"]].copy()
    z["metric"]="negative" if binary else "change"
    z["y"]=y[idx];z["n_train"]=n[idx]
    z["last"]=g.mature.iloc[n[idx]-1].values
    assert (z["last"]<z.release).all()
    z["separate"]=nonoverlap(z.assign(origin=z.start))
    z["U"]=[y[:n[i]].mean() for i in idx]
    z["hold"]=.5 if binary else 0.
    for name,cols in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra)]:
        x=g[cols].to_numpy()
        pred=np.array([ridge(x[:n[i]],y[:n[i]],x[i]) for i in idx])
        z[name]=np.clip(pred,.01,.99) if binary else pred
    return z
def score(v):
    binary=v.metric.iloc[0]=="negative"
    first=v.release.dt.year;last=v.mature.dt.year
    n=len(v);separate=v.separate.sum()
    support=n>=60 and separate>=20 and first.nunique()>=8 and (not binary or min(v.y.sum(),n-v.y.sum())>=15)
    p,q=np.where(v.end.values[:,None]<v.start.values[None,:])
    stats=dict(n=n,independent=separate,years=first.nunique(),first=v.release.min(),last=v.release.max(),
          yes=(v.y>0).sum() if binary else (v.y<0).sum())
    ok=True
    for power in ([2] if binary else [2,1]):
        e=v[["U","hold","S","C","Sx","Cx"]].sub(v.y,axis=0).abs().pow(power)
        avg=e.mean();suffix="" if power==2 else "_mae"
        stats.update({name+suffix:val for name,val in avg.items()})
        for name in ["S","C"]:
            delta=(e[name]-e[name+"x"]).values
            index=np.argmax(delta[p]+delta[q])
            def gain(mask):
                return delta[mask].sum()/e.loc[mask,name].sum()
            stay=~np.isin(np.arange(n),[p[index],q[index]])
            details=dict(gain=1-avg[name+"x"]/avg[name],trim=gain(stay),disjoint=gain(v.separate),
                    year=min(gain((first>j)|(last<j)) for j in range(first.min(),last.max()+1)),
                    exclude=gain((first>2021)|(last<2020)))
            ok &= (power==1 or details["gain"]>=.01) and min(details.values())>0 and avg[name+"x"]<min(avg.U,avg.hold)
            stats.update({name+"_"+a+suffix:b for a,b in details.items()})
    return dict(**stats,pass_screen=ok and support,outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",skill=stats["C_gain"])
def run():
    v=pd.read_csv("r1237/inputs.csv",parse_dates=["release"])
    y=pd.read_csv("r1238/labels.csv",parse_dates=["release","start","end","mature"])
    g=v.merge(y,on="release",validate="one_to_many")
    a=pd.concat([predict(d,b) for (k,h),d in g.groupby(["asset","h"]) for b in ([False,True] if k=="I" else [False])],ignore_index=True)
    out(a,"r1239/paths.csv")
    rows=[];checks=[]
    for (k,h,m),d in a.groupby(["asset","h","metric"]):
        info=dict(asset=k,h=h,metric=m)
        rows.append(dict(**info,id=f"BREADTH-{k}-{h}-{m}",**score(d)))
        lo,hi=d.healing.quantile([.1,.9])
        for name,z in [("omit_extreme",d[d.healing.between(lo,hi)]),("ordinary",d[d.delay<=45]),("one_per_month",d[~d.repeat]),
                    ("earlier",d[d.mature.dt.year<2019]),("recent",d[d.release.dt.year>=2019])]:
            err=z[["S","C","Sx","Cx","U","hold"]].sub(z.y,axis=0).pow(2).mean()
            checks.append(dict(**info,test=name,n=len(z),S_gain=1-err.Sx/err.S,C_gain=1-err.Cx/err.C,**err.to_dict()))
    f=pd.DataFrame(rows)
    out(f,"r1240/scores.csv")
    out(pd.DataFrame(checks),"r1241/diagnostics.csv")
    rev=pd.read_csv("r1233/revisions.csv",parse_dates=["release_date","prev_release"])
    rev["end"]=rev.release_date;rev["mature"]=rev.release_date
    rev["start"]=rev.release_date;rev["h"]=0;rev["asset"]="revision";rev["y"]=rev.rev
    ref=v.merge(rev,left_on="release",right_on="prev_release",validate="one_to_one",suffixes=("","_next"))
    z=predict(ref,False)
    out(z,"r1242/revisions.csv")
    out(pd.DataFrame([score(z)]),"r1242/comparison.csv")
    print(len(a),f.outcome.value_counts(),f[f.pass_screen].id.tolist())
if __name__=="__main__":run()
