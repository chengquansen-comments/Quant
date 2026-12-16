"""POLICY-SPLIT-ASSETS 1.0. Endogenous decompositions, shared response windows and support."""
from reaction1468 import pd,np,out,root,trading,calendar,legacy,coins,universe,store
from transmit1465 import blocks
from predict956 import nonoverlap
from hashlib import sha256
keys=["asset","clock","delay","h"]
small=["r21","v21","delta","DGS5","DGS10"]
large=small+["r5","r63","v5","v63","current","prior93","DGS5_prior","DGS10_prior","DGS5_follow","DGS10_follow"]
def dataset():
    meetings=pd.read_csv("r1456/meetings.csv").query("status=='ok'")
    x=pd.read_csv(root/"windows.csv.gz").query("valid")
    for k in ["origin","mature","end"]:x[k]=pd.to_datetime(x[k],format="mixed",utc=True)
    z=x.merge(meetings.rename(columns={"after":"day"}),on="day",validate="many_to_one")
    assert (z.meeting<z.day).all() and (z.origin>pd.to_datetime(z.day,utc=True)).all()
    return z,meetings
def fit(g,extra):
    q=g.sort_values("origin")
    n=np.searchsorted(q.mature.to_numpy(dtype="datetime64[ns]"),q.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    ix=np.flatnonzero(n>=48)
    if not len(ix):return [],np.nan
    assert q.mature.is_monotonic_increasing and q.origin.is_unique
    cols=large+extra
    x=q[cols].to_numpy(float)
    labels=["target"]+(["vol"] if q.risk_ok.all() else [])
    y=q[labels].to_numpy(float)
    assert np.isfinite(x).all() and np.isfinite(y).all()
    # Explicit simultaneous pair, since estimate1401.regress uses a single extra column.
    rows=[];checks=[]
    for t in ix:
        i=n[t]
        a=x[:i];b=y[:i]
        sx=a.std(axis=0);sx[sx<1e-12]=1
        mx=a.mean(axis=0);mean=b.mean(axis=0)
        z=(a-mx)/sx;test=(x[t]-mx)/sx
        estimates=[mean]
        for fields in [small,large,small+extra,cols]:
            j=[cols.index(k) for k in fields];r=z[:,j]
            beta=np.linalg.solve(r.T@r+4*np.eye(len(j)),r.T@(b-mean))
            estimates.append(mean+test[j]@beta)
            if t==ix[0] or t==ix[-1]:
                reference=np.linalg.lstsq(np.vstack([r,2*np.eye(len(j))]),np.vstack([b-mean,np.zeros((len(j),len(labels)))]),rcond=None)[0]
                checks.append(abs(test[j]@(reference-beta)).max())
        rows.append(np.column_stack(estimates))
    assert max(checks)<1e-8
    v=q.iloc[ix][keys+["day","meeting","delta","origin","end","mature"]].copy()
    v["n_train"]=n[ix];v["last"]=q.mature.iloc[n[ix]-1].array
    assert (v["last"]<v.origin).all()
    v["separate"]=nonoverlap(v)
    v["five"]=np.sign(x[ix,-2]);v["ten"]=np.sign(x[ix,-1])
    p=np.stack(rows);outputs=[]
    for j,label in enumerate(labels):
        d=v.copy();d["measure"]=label;d["truth"]=y[ix,j]
        d["hold"]=0. if j==0 else q.v21.to_numpy()[ix]
        d[["U","S","C","Sx","Cx"]]=p[:,j,:]
        outputs.append(d)
    return outputs,max(checks)
def measure(v):
    v=v.sort_values("origin")
    o=v.origin.dt.year;e=v.mature.dt.year
    sides=min(min(v[k].gt(0).sum(),v[k].lt(0).sum()) for k in ["five","ten"])
    support=len(v)>=60 and v.separate.sum()>=20 and o.nunique()>=8 and sides>=10
    result=dict(n=len(v),independent=v.separate.sum(),years=o.nunique(),least=sides,first=v.day.min(),last=v.day.max())
    a=v.origin.to_numpy(dtype="datetime64[ns]");b=v.end.to_numpy(dtype="datetime64[ns]")
    i,j=np.where(b[:,None]<=a[None,:])
    loss=v[["U","hold","S","C","Sx","Cx"]].sub(v.truth,axis=0).abs()
    mae=loss.mean();sq=loss**2;avg=sq.mean()
    result.update(avg.to_dict())
    wins=True
    for k in ["S","C"]:
        delta=(sq[k]-sq[k+"x"]).to_numpy()
        def gain(mask):
            den=sq.loc[mask,k].sum()
            return delta[mask].sum()/den if den>0 else np.nan
        if len(i):
            top=np.argmax(delta[i]+delta[j])
            trim=gain(~np.isin(np.arange(len(v)),[i[top],j[top]]))
        else:trim=np.nan
        diag=dict(gain=gain(o.notna()),trim=trim,separate=gain(v.separate),recent=gain(o>=2022),
            gfc=gain((o>2009)|(e<2008)),clean=gain((o>2021)|(e<2020)),mae=1-mae[k+"x"]/mae[k],
            omit=min((gain((o>t)|(e<t)) for t in range(o.min(),e.max()+1) if ((o>t)|(e<t)).any()),default=np.nan))
        wins &= diag["gain"]>=.01 and all(q>0 for q in diag.values()) and avg[k+"x"]<min(avg.U,avg.hold) and mae[k+"x"]<min(mae.U,mae.hold)
        result.update({k+"_"+j:w for j,w in diag.items()})
        result[k+"_unchanged"]=gain(v.delta.eq(0))
    return dict(**result,support=support,pass_screen=bool(wins and support))
def run():
    a,x=dataset();rows=[];checks=[]
    for key,g in a.groupby(keys):
        for f,extra in blocks.items():
            models,err=fit(g,extra)
            rows.extend(v.assign(form=f) for v in models)
            checks.append(dict(zip(keys,key),form=f,available=len(g),predicted=len(models[0]) if models else 0,gap=err))
    out(pd.DataFrame(checks),"r1469/support.csv")
    p=pd.concat(rows,ignore_index=True)
    cache=root/"estimates.csv.gz"
    store(p,cache)
    regs=[]
    for file in [root/"windows.csv.gz",cache]:
        regs.append(dict(file=file.name,size=file.stat().st_size,sha256=sha256(file.read_bytes()).hexdigest()))
    out(pd.DataFrame(regs),"r1469/cache.csv")
    met=[];joint=[]
    for k,g in p.groupby(keys+["measure","form"]):
        met.append(dict(zip(keys+["measure","form"],k),**measure(g)))
    for (asset,clock,delay,target,form),g in p.groupby(["asset","clock","delay","measure","form"]):
        terms=(calendar if asset in coins else trading)[int(target=="vol"):]
        if asset=="DGS2" and target=="vol":terms=terms[1:]
        common=set.intersection(*(set(g[g.h==h].meeting) for h in terms))
        for h,v in g[g.meeting.isin(common)].groupby("h"):
            err=v[["S","C","Sx","Cx"]].sub(v.truth,axis=0).pow(2).mean()
            joint.append(dict(asset=asset,clock=clock,delay=delay,measure=target,form=form,h=h,n=len(v),
                 independent=nonoverlap(v).sum(),S_gain=1-err.Sx/err.S,C_gain=1-err.Cx/err.C))
    d=pd.DataFrame(met);z=pd.DataFrame(joint)
    out(d,"r1469/metrics.csv");out(z,"r1470/shared.csv")
    other=pd.read_csv("r289/clock.csv",parse_dates=["Date"])
    release=pd.DatetimeIndex(pd.to_datetime(other.date_time).sort_values()).tz_localize("America/New_York").tz_convert("UTC")
    main=p[(p.clock=="slow")&(p.delay==0)&(p.measure=="target")&(p.form=="real")].copy()
    main["subsequent"]=release.searchsorted(main.end,side="right")-release.searchsorted(main.origin,side="right")
    out(main.groupby(["asset","h"]).agg(n=("day","size"),more=("subsequent",lambda x:x.gt(0).sum()),median=("subsequent","median")).reset_index(),"r1471/overlap.csv")
    result=[];missing=[]
    for k in legacy+universe:
        for target in ["target","vol"]:
            for h in (calendar if k in coins else trading)[int(target=="vol"):]:
                f=d[(d.asset==k)&(d.measure==target)&(d.h==h)]
                if not len(f):
                    missing.append(dict(asset=k,h=h,measure=target,reason="zero_vol_or_no_full_window"));continue
                q=z[(z.asset==k)&(z.measure==target)&(z.h==h)]
                b=f[(f.clock=="slow")&(f.form=="real")&(f.delay==0)].iloc[0]
                enough=len(f)==8 and f.support.all()
                passes=enough and f.pass_screen.all() and len(q)==8 and (q[["S_gain","C_gain"]]>0).all().all()
                result.append(dict(id=f"SPLIT-{k}-{target}-{h}",asset=k,h=h,measure=target,n=b.n,independent=b.independent,
                    skill=b.C_gain,simple=b.S_gain,successes=f.pass_screen.sum(),min_n=f.n.min(),pass_screen=passes,
                    outcome="BLOCKED" if not enough else "EXPLORATORY" if passes else "REJECTED"))
    out(pd.DataFrame(missing),"r1472/unavailable.csv")
    report=pd.DataFrame(result)
    out(report,"r1472/scores.csv")
    assert len(result)+len(missing)==176
    print(len(p),report.outcome.value_counts(),d.pass_screen.sum())
if __name__=="__main__":run()
