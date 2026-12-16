"""Weekly origin and first edition targets, using no later archival lookbacks."""
from weekly1333 import first,panel,pd,np,out,names
def make(data,dates):
    history=[];changes=[];labels=[]
    for t in dates:
        info=dict(version=t)
        if any(t not in data[k] for k in names):
            history.append(dict(**info,status="missing"));continue
        c=data["credit"][t]
        e=c.index[-1];r=data["risk"][t]
        info.update(end=e,risk_week=r.index[-1],age=(t-e).days)
        if r.index[-1]!=e:
            history.append(dict(**info,status="mismatch"));continue
        if not all(pd.date_range(end=e,periods=14,freq="W-FRI").isin(data[k][t].index).all() for k in names):
            history.append(dict(**info,status="gap"));continue
        previous=dates[dates.get_loc(t)-1] if t>dates[0] else None
        for k,a in zip(names,[c,r]):
            info[k]=a[e]
            for w in [1,4,13]:
                info[k+str(w)]=round(a[e]-a[e-pd.Timedelta(weeks=w)],10)
            if previous in data[k]:
                p=data[k][previous];old=p.index[-1]
                if old in a.index:
                    assert e>=old
                    delta=a[e]-p[old]
                    revision=a[old]-p[old];move=a[e]-a[old]
                    assert abs(delta-revision-move)<1e-9
                    changes.append(dict(version=t,axis=k,prior=previous,end=e,before=old,weeks=(e-old).days//7,
                        old=p[old],new=a[e],delta=delta,revision=revision,move=move,
                        opposed=delta*move<-1.e-12,flat_new=abs(move)<1e-10,flat_revision=abs(revision)<1e-10))
        history.append(dict(**info,status="ok"))
        for h in [1,4,13]:
            u=e+pd.Timedelta(weeks=h)
            pub,why=first(data["credit"],dates,t,u)
            for w in [4,13]:
                base=u-pd.Timedelta(weeks=w)
                mechanical=round(c[e]-c[base],10) if h<=w else np.nan
                record=dict(origin=t,known=e,end=u,base=base,h=h,w=w,mature=pub,
                    prior=info["credit"+str(w)],known_part=mechanical,days=(u-t).days,
                    full_week=u-pd.Timedelta(days=6)>t,not_ended=u>t)
                if pub is None:
                    labels.append(dict(**record,status=why));continue
                z=data["credit"][pub]
                if not pd.date_range(base,u,freq="W-FRI").isin(z.index).all():
                    labels.append(dict(**record,status="gap"));continue
                assert pub>t and pub>u
                value=round(z[u]-z[base],10)
                record.update(latest=z.index[-1],extra=(z.index[-1]-u).days//7,y=int(value>0),value=value,
                              error=round(value-mechanical,10) if h<=w else value)
                if h<=w and e in z.index:
                    record.update(movement=z[u]-z[e],revision=z[e]-z[base]-mechanical)
                    assert abs(value-mechanical-record["movement"]-record["revision"])<1e-8
                labels.append(dict(**record,status="ok"))
    return pd.DataFrame(history),pd.DataFrame(changes),pd.DataFrame(labels)
def run():
    data,dates,_=panel()
    x,z,d=make(data,dates)
    out(x,"r1334/inputs.csv")
    out(z,"r1334/changes.csv")
    out(d,"r1334/labels.csv")
    support=d.groupby(["w","h","status"]).agg(n=("origin","size"),whole_week=("full_week","sum"),
          ended=("not_ended",lambda a:(~a).sum()),positive=("y","sum"),min_days=("days","min"),max_days=("days","max"),
          bundled=("extra",lambda a:a.gt(0).sum())).reset_index()
    out(support,"r1334/support.csv")
    print(x.status.value_counts(),support.to_string(index=False))
if __name__=="__main__":run()
