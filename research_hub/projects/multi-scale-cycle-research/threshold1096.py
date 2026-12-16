"""Separate deterministic impossibility from actual warning probabilities."""
from turn422 import pd,np,out,ridge
s=["amplitude","phase","logage"]
c=s+["mechanical","momentum"]
add=["value0","phase0","value1","phase1"]
def model(g):
    d=g[g.watch].dropna(subset=c+add+["y","mature","median"]).sort_values("origin")
    assert d.mature.is_monotonic_increasing
    rows=[]
    for i,row in d.iterrows():
        train=d[d.mature<row.origin]
        y=train.y.to_numpy()
        if min(sum(y),len(y)-sum(y))<3 or len(y)<24:continue
        result=dict(axis=row.axis,origin=row.origin,mature=row.mature,n_train=len(y),last=train.mature.max(),gap=row.gap,
              y=row.y,phase=row.phase,period=row.period,flip=row.flip,zero=row.zero,median=row["median"],cut=row.cut,
              revision=row.revision,mechanical=row.mechanical,U=y.mean(),constant=.5)
        for lab,cols in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
            p=ridge(train[cols].to_numpy(float),y,row[cols].to_numpy(float))
            result[lab]=np.clip(p,.01,.99)
        rows.append(result)
    z=pd.DataFrame(rows)
    assert (z["last"]<z.origin).all()
    return z
def run():
    f=pd.read_csv("r1091/origins.csv",parse_dates=["origin","mature"])
    metrics=[];paths=[];records=[];base=[]
    for k,g in f.groupby("axis"):
        z=model(g)
        paths.append(z)
        labs=["S","Sx","C","Cx","U","constant","zero","median","mechanical"]
        err=z[labs].sub(z.y,axis=0).pow(2)
        means=err.mean()
        y=z.y.eq(1)
        support=len(z)>=60 and z.origin.dt.year.nunique()>=8 and min(sum(y),sum(~y))>=15 and sum(y)>=20
        stats=dict(id=f"PRECONFIRM-{k}",asset=k,n=len(z),yes=sum(y),no=sum(~y),years=z.origin.dt.year.nunique(),
                 first=z.origin.min(),end=z.origin.max(),**means.to_dict())
        o=z.origin.dt.year;e=z.mature.dt.year
        ok=True
        for name in ["C","S"]:
            delta=err[name]-err[name+"x"]
            def gain(mask):return delta[mask].sum()/err.loc[mask,name].sum()
            annual=min(gain((o>t)|(e<t)) for t in range(o.min(),e.max()+1))
            info=dict(gain=1-means[name+"x"]/means[name],omit=annual,clean=gain((o>2021)|(e<2020)),
                 stable=gain(z.flip.eq(0)),drop=gain(~z.index.isin(delta.nlargest(2).index)))
            ok &= info["gain"]>=.01 and min(info.values())>0 and means[name+"x"]<min(.25,means.U,means.mechanical)
            stats.update({name+"_"+key:v for key,v in info.items()})
        metrics.append(dict(**stats,skill=stats["C_gain"],pass_screen=support and ok,
                  outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED"))
        for lab in labs:
            predict=z[lab]>.5
            records.append(dict(axis=k,model=lab,n=len(z),tp=sum(y&predict),tn=sum(~y&~predict),
                fp=sum(~y&predict),fn=sum(y&~predict),frequency=z.y.mean(),avg=z[lab].mean(),brier=means[lab]))
        all_known=g[g.y.notna()]
        active=all_known[all_known.watch]
        assert not all_known[~all_known.watch].y.sum()
        for stage,v in [("complete",all_known),("watch",active),("scored",z)]:
            guess=v.zero if stage!="complete" else v.zero*v.watch
            base.append(dict(axis=k,group=stage,n=len(v),positive=v.y.sum(),median=v.gap.median(),min_days=v.gap.min(),
                max_days=v.gap.max(),never=1-v.y.mean(),always=v.y.mean(),zero_accuracy=guess.eq(v.y).mean()))
    out(pd.concat(paths,ignore_index=True),"r1093/predictions.csv")
    out(pd.DataFrame(metrics),"r1094/scores.csv")
    out(pd.DataFrame(records),"r1094/alerts.csv")
    out(pd.DataFrame(base),"r1095/all.csv")
    out(f[f.watch&f.mature.isna()][["axis","period","origin","phase","cut","known_history","mechanical"]],"r1096/unscored.csv")
    print(pd.DataFrame(metrics)[["asset","n","yes","no","C_gain","S_gain","outcome"]])
if __name__=="__main__":run()
