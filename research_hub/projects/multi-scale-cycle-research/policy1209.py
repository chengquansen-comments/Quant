"""POLICY-DIRECTION-TIMING 1.0. Estimate the first action rather than the end-level change."""
from long978 import pd,np,out,prices
from timing1152 import project
from predict956 import nonoverlap
from turn422 import ridge
labels=["pause","extend","reverse"]
S=["level","previous","elapsed","change"]
K=S+["I","P","M","spread","slope","two_gap","curve","two_move"]
def targets():
    current=pd.read_csv("r1190/inputs.csv")
    moves=pd.read_csv("r690/actions.csv",parse_dates=["date"]).set_index("date")
    moves["episode"]=moves.dir.ne(moves.dir.shift()).cumsum()
    d=-prices()[1][0]/100
    data=[];known=[]
    for u in current.itertuples():
        t=pd.Period(u.origin)
        if t>pd.Period("2026-08"):continue
        day=t.end_time.normalize()
        old=moves.loc[:day]
        recent=old[old.index.to_period("M")>t-2]
        history=old.iloc[-1]
        prior=dict(origin=t,level=history.midpoint,previous=history.dir,elapsed=np.log1p((day-old.index[-1]).days),
               previous_day=old.index[-1],episode=history.episode,change=recent.delta.sum(),acted=int(len(recent)>0),
               flat=int(recent.delta.sum()==0),I=u.I,P=u.P,M=u.M,C=u.C,spread=u.spread,slope=u.slope)
        for name,lag in [("fast",0),("slow",93)]:
            rates=d.loc[:day-pd.Timedelta(days=lag)]
            assert len(rates)>63
            known.append(dict(**prior,regime=name,market=rates.index[-1],two_gap=rates.DGS2.iloc[-1]-history.midpoint,
                       curve=rates.DGS10.iloc[-1]-rates.DGS2.iloc[-1],two_move=rates.DGS2.iloc[-1]-rates.DGS2.iloc[-64]))
        for h in [1,3,6,12]:
            if t+h>pd.Period("2026-08"):continue
            v=moves[(moves.index>day)&(moves.index<=(t+h).end_time)]
            result="pause"
            if len(v):result="extend" if v.dir.iloc[0]==history.dir else "reverse"
            data.append(dict(origin=t,h=h,mature=t+h+1,start=(t+1).start_time,end=(t+h).end_time.normalize(),task=result,
                    first=v.index.min(),run=v.episode.iloc[0] if len(v) else None,
                    any_reverse=bool(v.switch.any()),first_reverse=v[v.switch].index.min()))
    x=pd.DataFrame(known);y=pd.DataFrame(data)
    out(x,"r1204/policy.csv");out(y,"r1205/first.csv")
    out(y.groupby(["h","task"]).agg(n=("origin","size"),actions=("first","nunique"),runs=("run","nunique"),
             eventual=("any_reverse","sum"),unique_reverse=("first_reverse","nunique")).reset_index(),"r1205/support.csv")
    return x.merge(y,on="origin").dropna(subset=K+["C"])
def predict(g):
    d=g.sort_values("origin")
    y=(d.task.to_numpy()[:,None]==np.array(labels)[None,:]).astype(float)
    n=np.searchsorted(d.mature.array.asi8,d.origin.array.asi8,side="left")
    counts=np.vstack([np.zeros(3),y.cumsum(axis=0)])[n]
    at=np.where((counts.min(axis=1)>=3)&(n>=60))[0]
    if not len(at):return None
    z=d.iloc[at][["regime","origin","h","start","end","mature","task","first","run","acted","flat","any_reverse"]].copy()
    z["n_train"]=n[at];z["last"]=d.mature.iloc[n[at]-1].values
    assert (z["last"]<z.origin).all()
    z["separate"]=nonoverlap(z.assign(origin=z.start))
    flags=d.acted.to_numpy()
    u=[]
    for i in at:
        train=y[:n[i]][flags[:n[i]]==flags[i]]
        u.append((train.sum(axis=0)+1)/(len(train)+3))
    preds={"U":counts[at]/n[at,None],"conditional":np.array(u)}
    for name,cols in [("S",S),("K",K),("Sx",S+["C"]),("Kx",K+["C"])]:
        x=d[cols].to_numpy(float)
        values=[]
        for i in at:
            count=n[i];tr=x[:count];target=y[:count]
            mu=tr.mean(axis=0);sd=tr.std(axis=0);sd[sd<1.e-12]=1
            a=(tr-mu)/sd;b=(x[i]-mu)/sd;m=target.mean(axis=0)
            beta=np.linalg.solve(a.T@a+4*np.eye(len(cols)),a.T@(target-m))
            values.append(m+b@beta)
        preds[name]=project(np.stack(values))
    for m,v in preds.items():z[[m+"_"+k for k in labels]]=v
    return z
def scores(g):
    y=(g.task.to_numpy()[:,None]==np.asarray(labels)[None,:]).astype(float)
    err={m:(g[[m+"_"+k for k in labels]].to_numpy()-y)**2 for m in ["U","conditional","S","K","Sx","Kx"]}
    start=g.origin.dt.year;end=g.mature.dt.year
    scores=[];splits=[]
    for lab,j in [("three",None),("extend",1),("reverse",2)]:
        loss=pd.DataFrame({k:a.sum(axis=1) if j is None else a[:,j] for k,a in err.items()},index=g.index)
        for group,mask in [("all",g.acted>=0),("recent_move",g.acted==1),("no_move",g.acted==0)]:
            if not mask.any():continue
            cost=loss[mask].mean()
            splits.append(dict(task=lab,group=group,n=mask.sum(),**cost.to_dict(),S_gain=1-cost.Sx/cost.S,K_gain=1-cost.Kx/cost.K))
        for m in ["S","K"]:
            old=loss[m];p=loss[m+"x"];diff=old-p
            def gain(q):
                den=old[q].sum()
                return diff[q].sum()/den if den else np.nan
            top=diff.groupby(g["first"]).sum().nlargest(2).index
            metrics=dict(gain=1-p.sum()/old.sum(),drop=gain(~g["first"].isin(top)),clean=gain((start>2021)|(end<2020)),
                     independent=gain(g.separate),year=min(gain((start>q)|(end<q)) for q in range(start.min(),end.max()+1)))
            ok=metrics["gain"]>=.01 and min(metrics.values())>0 and p.mean()<min(loss.U.mean(),loss.conditional.mean())
            scores.append(dict(task=lab,model=m,pass_gate=ok,**metrics))
    return splits,scores
def run():
    d=targets()
    paths=[];splits=[];parts=[];support=[]
    for (reg,h),g in d.groupby(["regime","h"]):
        z=predict(g)
        if z is None:continue
        paths.append(z)
        info=dict(regime=reg,h=h)
        a,b=scores(z)
        splits.extend([dict(**info,**v) for v in a]);parts.extend([dict(**info,**v) for v in b])
        count=dict(n=len(z),independent=z.separate.sum(),years=z.origin.dt.year.nunique())
        for m in labels:
            v=z[z.task==m];count[m]=len(v)
            count[m+"_actions"]=v["first"].nunique()
        ok=count["independent"]>=20 and count["years"]>=8 and len(z)>=60 and min(count[m] for m in labels)>=15 and min(count[m+"_actions"] for m in labels[1:])>=10
        support.append(dict(**info,**count,supported=bool(ok)))
    paths=pd.concat(paths,ignore_index=True);v=pd.DataFrame(splits);r=pd.DataFrame(parts);s=pd.DataFrame(support)
    out(paths,"r1206/paths.csv");out(v,"r1207/groups.csv");out(r,"r1208/diagnostics.csv");out(s,"r1208/support.csv")
    final=[]
    for h,g in s.groupby("h"):
        enough=g.supported.all() and len(g)==2
        scored=r[(r.h==h)&r.task.isin(["three","reverse"])]
        ok=enough and scored.pass_gate.all()
        target=scored[(scored.model=="K")&scored.task.eq("reverse")]
        final.append(dict(id=f"POLICY-DIRECTION-{h}",asset="policy",h=h,n=g.n.min(),distinct=g.reverse_actions.min(),
                   skill=target.gain.min(),best=target.gain.max(),pass_screen=ok,outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"))
    out(pd.DataFrame(final),"r1209/scores.csv");print(pd.DataFrame(final).to_string(index=False))
if __name__=="__main__":run()
