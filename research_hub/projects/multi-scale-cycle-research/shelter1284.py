"""Fixed archive windows. Score the housing exclusion and medical exclusion separately."""
from forecast1196 import pd,np,out,ridge,nonoverlap,Path,gzip
def measure(z):
    y=z.origin.dt.year;t=z.mature.dt.year
    start=z.start.array.asi8;end=z.end.array.asi8
    i,j=np.where(end[:,None]<start[None,:])
    info=dict(n=len(z),independent=z.separate.sum(),years=y.nunique(),plus=sum(z.side>0),minus=sum(z.side<0),first=z.origin.min(),last=z.origin.max())
    enough=len(z)>=60 and y.nunique()>=8 and z.separate.sum()>=20 and min(info["plus"],info["minus"])>=10
    years=list(range(y.min(),t.max()+1))
    empty=[yr for yr in years if not ((y>yr)|(t<yr)).any()]
    info["no_coverage_years"]="|".join(map(str,empty)) or "none"
    ok=not empty
    for p in [2,1]:
        suffix="" if p==2 else "_mae"
        err=z[["S","C","U","hold","Sx","Cx"]].sub(z.y,axis=0).abs().pow(p)
        m=err.mean();info.update({a+suffix:b for a,b in m.items()})
        for b in ["S","C"]:
            delta=(err[b]-err[b+"x"]).values
            def gain(q):
                return delta[q].sum()/err.loc[q,b].sum() if err.loc[q,b].sum()>0 else np.nan
            peak=np.argmax(delta[i]+delta[j])
            keep=~np.isin(np.arange(len(z)),[i[peak],j[peak]])
            sub=dict(gain=1-m[b+"x"]/m[b],drop=gain(keep),clean=gain((y>2021)|(t<2020)),separate=gain(z.separate),
                 year=min(gain((y>r)|(t<r)) for r in range(y.min(),t.max()+1)))
            if empty:sub["year"]=np.nan
            ok &= (p==1 or sub["gain"]>=.01) and min(sub.values())>0 and m[b+"x"]<min(m.U,m.hold)
            info.update({b+"_"+j+suffix:w for j,w in sub.items()})
    return dict(**info,pass_screen=bool(enough and ok),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
def model(v,asset,channel,era):
    s=["recent","prior"]
    c=s+[k for k in ["I","P","M","C"] if k!=asset]+["spread","slope","oil","I_fast","P_fast"]
    added=[channel,channel+"_old"]
    a=v.dropna(subset=c+added+["y","hold"]).sort_values("origin")
    if era=="published":a=a[a.era=="published"]
    n=np.searchsorted(a.mature.array.asi8,a.origin.array.asi8,side="left")
    ix=np.where(n>=60)[0]
    if not len(ix):return None
    z=a.iloc[ix][["origin","asset","h","y","hold","mature","oil"]].copy()
    z["period"]=era;z["channel"]=channel
    z["last"]=a.mature.iloc[n[ix]-1].values;z["n_train"]=n[ix]
    assert (z["last"]<z.origin).all()
    z["side"]=np.sign(a[channel].values[ix])
    z["start"]=z.origin+1;z["end"]=z.origin+z.h
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    y=a.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    for name,f in [("S",s),("C",c),("Sx",s+added),("Cx",c+added)]:
        X=a[f].to_numpy()
        z[name]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
    return z
def run():
    x=pd.read_csv("r1281/targets.csv")
    for col in ["origin","mature"]:x[col]=pd.PeriodIndex(x[col],freq="M")
    trials=[];checks=[];joint=[]
    for (k,h),v in x.groupby(["asset","h"]):
        for era in ["all","published"]:
            items={}
            for key in ["housing","medical"]:
                z=model(v,k,key,era)
                if z is None:continue
                items[key]=z
                stat=measure(z)
                support=stat["n"]>=60 and stat["years"]>=8 and stat["independent"]>=20 and min(stat["plus"],stat["minus"])>=10
                beats_zero=bool(max(stat["Sx"],stat["Cx"])<z.y.pow(2).mean() and
                              max(stat["Sx_mae"],stat["Cx_mae"])<z.y.abs().mean())
                checks.append(dict(asset=k,h=h,period=era,channel=key,beats_zero=beats_zero,
                               eligible=support,accepted=support and beats_zero and stat["pass_screen"],**stat))
                trials.append(z)
            if len(items)==2:
                same=set(items["housing"].origin)&set(items["medical"].origin)
                for key,b in items.items():
                    y=b[b.origin.isin(same)]
                    if y.empty:continue
                    e=y[["S","C","Sx","Cx","U","hold"]].sub(y.y,axis=0).pow(2).mean()
                    joint.append(dict(asset=k,h=h,period=era,channel=key,n=len(y),S_gain=1-e.Sx/e.S,C_gain=1-e.Cx/e.C,**e.to_dict()))
    z=pd.concat(trials,ignore_index=True)
    path=Path("r1282/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    a=pd.DataFrame(checks)
    out(a,"r1283/details.csv");out(pd.DataFrame(joint),"r1284/shared.csv")
    summary=[]
    for (k,h,key),d in a.groupby(["asset","h","channel"]):
        first=d[d.period=="all"].iloc[0]
        ok=len(d)==2 and d.accepted.all()
        enough=len(d)==2 and d.eligible.all()
        summary.append(dict(id=f"EXCL-{key}-{k}-{h}",asset=k,h=h,channel=key,n=first.n,subsample=d.n.min(),
                distinct=d.independent.min(),skill=first.C_gain,simple=first.S_gain,criteria=d.accepted.sum(),
                pass_screen=ok,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    f=pd.DataFrame(summary)
    out(f,"r1283/scores.csv")
    print(len(z),f.groupby(["channel","outcome"]).size(),f[f.criteria>0].round(4).to_string(index=False))
if __name__=="__main__":run()
