"""BRENT-CLOCK 1.0. Recover observable additions and revisions, keeping the source calendar explicit."""
from brent1583 import pd,Path,out,root,name,design,load,hashlib
import numpy as np
def sources():
    target=Path("r1601/archive.csv")
    if not target.exists():
        items=pd.read_csv(root/"steps.csv")
        assert len(items)==82 and items.n.sum()==812
        items=items.rename(columns={"status":"first_attempt"})
        for i,job in items.iterrows():
            p=root/job.file
            sha=hashlib.sha256(p.read_bytes()).hexdigest()
            if job.first_attempt=="ok":assert job.sha256==sha
            else:items.loc[i,"sha256"]=sha
        out(items,target)
    jobs=pd.read_csv(target)
    dates=pd.read_csv("r1583/versions.csv")
    versions={}
    for i,job in jobs.iterrows():
        days=dates[dates.group==i].version.tolist()
        assert design(name,days)["url"]==job.url
        x=load(job)
        for t in x:versions[t]=x[t].dropna()
    assert list(versions)==list(pd.to_datetime(dates.version))
    return versions
def run():
    for n in range(1601,1603):Path("r"+str(n)).mkdir(exist_ok=True)
    versions=sources()
    summary=[];changes=[];observations=[]
    seen=set();prior=None
    for t,x in versions.items():
        info=dict(version=t,earliest=x.index.min(),last=x.index.max(),size=len(x),age=(t-x.index.max()).days)
        if prior is None:
            summary.append(dict(**info,initial=True))
        else:
            a=prior[prior.index>=t-pd.Timedelta(days=120)]
            overlap=x.index.intersection(a.index)
            mod=overlap[x.loc[overlap].ne(a.loc[overlap]).to_numpy()]
            lost=a.index.difference(x.index)
            fresh=x.index.difference(prior.index)
            ahead=fresh[fresh>prior.index.max()]
            back=fresh.difference(ahead)
            summary.append(dict(**info,initial=False,added=len(ahead),deleted=len(lost),revised=len(mod),backfilled=len(back)))
            for event,ix in [("change",mod),("removed",lost),("backfill",back)]:
                for u in ix:
                    changes.append(dict(version=t,day=u,event=event,previous=a.get(u,np.nan),now=x.get(u,np.nan)))
            for u in ahead:
                if u not in seen:observations.append(dict(day=u,available=t,days=(t-u).days,value=x[u]))
        seen.update(x.index)
        prior=x
    d=pd.DataFrame(observations)
    assert d.day.is_monotonic_increasing and d.day.is_unique and d.available.is_monotonic_increasing
    out(d,"r1602/first.csv")
    out(pd.DataFrame(changes,columns=["version","day","event","previous","now"]),"r1602/revisions.csv")
    v=pd.DataFrame(summary)
    out(v,"r1602/batches.csv")
    print(len(d),v[["added","deleted","revised","backfilled"]].sum(),v.age.describe(),d.days.describe())
if __name__=="__main__":run()
