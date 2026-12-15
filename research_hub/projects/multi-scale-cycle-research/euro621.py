"""RTD-CARRY 1.0. Use complete single-timestamp snapshots. Never mix level bases."""
from coverage613 import extract,series,path,hashlib
from turn422 import ridge,out,pd,np,Path,json
from carry458 import delta,fixed,timeline
from cycle416 import load
from challenge483 import classify
from functools import lru_cache
@lru_cache(None)
def raw(code):
    locked=json.loads(Path("r613/inputs.json").read_bytes())[code]
    assert hashlib.sha256(path(code).read_bytes()).hexdigest()==locked["sha256"]
    a=extract(code)
    t=a[(a.ACTION=="Replace")&(a.OBS_VALUE>0)]
    x=t.pivot(index="date",columns="month",values="OBS_VALUE")
    return a,x
def candidates(k):
    a,x=raw(k)
    valid=pd.period_range("2001Q1","2026Q3",freq="Q")
    rows=[];data={key:np.full((len(valid),4),np.nan) for key in ["first","final"]}
    for i,q in enumerate(valid):
        frame=x[(x.index>=q.start_time)&(x.index<=q.end_time)].reindex(columns=pd.period_range(q-5,q-1,freq="Q")).dropna()
        r=dict(series=k,q=q,n=len(frame),final_valid=False)
        if len(frame):
            t=frame.index[-1]
            changed=a[(a.date>t)&(a.date<=q.end_time)&a.month.between(q-5,q-1)]
            erased=a[(a.ACTION=="Delete")&(a.date>frame.index[0])&(a.date<=q.end_time)&a.month.between(q-5,q-1)]
            last_valid=not len(changed)
            r.update(first=frame.index[0],last=t,days=(t-frame.index[0]).days,
                     later=len(changed),deleted=len(erased),final_valid=last_valid)
            for name,loc,eligible in [("first",0,not len(erased)),("final",-1,last_valid)]:
                # Reject rows with provisional flags outside A/E.
                flag=a[(a.date==frame.index[loc])&(a.ACTION=="Replace")&a.month.between(q-5,q-1)].OBS_STATUS
                if not flag.isin(["A","E"]).all():raise ValueError("Unknown publication flags")
                if eligible:data[name][i]=400*np.diff(np.log(frame.iloc[loc].values))
        rows.append(r)
    return pd.DataFrame(rows),{name:pd.DataFrame(v,index=valid,columns=list("abcd")) for name,v in data.items()}
def train(reference):
    t=timeline(reference).loc[:"2026Q3"]
    z=t.apply(lambda r:delta(r.values),axis=1)
    pool=[]
    for q in t.index:
        seq=z.loc[q:q+3].values
        if len(seq)!=4 or not np.isfinite(seq).all():continue
        x=t.loc[q].values
        d=np.sign(seq[0])
        if not d:continue
        pool.append((q+3,np.r_[seq[0],d],np.r_[x,d,x*d],seq[1:]-fixed(x),classify(seq[1:],d)))
    return pool
def remeasure(k,q,limit):
    a,x=raw(k)
    dates=pd.period_range(q-5,q+2,freq="Q")
    z=x.loc[:limit].reindex(columns=dates).dropna()
    if z.empty:return None,None
    after=a[(a.date>z.index[-1])&(a.date<=limit)&a.month.isin(dates)]
    if len(after):return None,None
    r=400*np.diff(np.log(z.iloc[-1].values))
    m=[delta(r[j:j+4]) for j in range(4)]
    return classify(np.array(m[1:]),np.sign(m[0])),int(r[-2]<0)
def test(k,choice,t,pool):
    rows=[]
    z=t.apply(lambda r:delta(r.values),axis=1)
    for q in t.index:
        v=z.loc[q:q+3].values
        if len(v)!=4 or not np.isfinite(v).all():continue
        d=np.sign(v[0])
        if not d:continue
        x=t.loc[q].values
        tr=[r for r in pool if r[0]<q]
        if len(tr)<40:continue
        y=np.array([r[4] for r in tr])
        controls=[]
        for col,features in [(1,np.r_[v[0],d]),(2,np.r_[x,d,x*d])]:
            controls.append(np.clip(ridge(np.stack([r[col] for r in tr]),y,features),.01,.99))
        m=(fixed(x)+np.stack([r[3] for r in tr]))*d
        hit=(m[:,0]>1e-10)&(m[:,1]<-1e-10)&(m[:,2]<-1e-10)
        revised,neg=remeasure(k,q,pd.Period("2026Q3").end_time)
        val=classify(v[1:],d)
        new=classify(v[1:]-fixed(x),d)
        rows.append(dict(series=k,edition=choice,origin=q,last_train=tr[-1][0],mature=q+3,training=len(tr),
             y=val,sign=d,S=(hit.sum()+.5)/(len(tr)+1),U=y.mean(),B=controls[0],F=controls[1],
             known_component=fixed(x)[1],new_component=v[2]-fixed(x)[1],
             same_vintage=revised,negative_new_growth=int(t.loc[q+2,"d"]<0),negative_updated=neg,
             residual_sign_path=new))
    return pd.DataFrame(rows)
def metrics(g):
    if g.empty:return dict(n=0,outcome="BLOCKED")
    loss=g[["S","F","U","B"]].sub(g.y,axis=0).pow(2).mean()
    return dict(n=len(g),hits=int(g.y.sum()),first=g.origin.min(),last=g.origin.max(),
          **loss.to_dict(),vs_F=1-loss.S/loss.F,vs_U=1-loss.S/loss.U,
          corr=g.known_component.corr(g.new_component),outcome="BLOCKED" if len(g)<100 or min(g.y.sum(),len(g)-g.y.sum())<30 else "DESCRIPTIVE")
def main():
    growth,price=map(train,load())
    time=[];points=[];tests=[];overlap=[];subsets=[];revisions=[]
    for k in series:
        timing,both=candidates(k)
        time.append(timing)
        z=both["final"].apply(lambda r:delta(r.values),axis=1)
        w=both["first"].apply(lambda r:delta(r.values),axis=1)
        overlap.append(dict(series=k,first=w.count(),last=z.count(),common=(z*w).count(),
             flip=(z*w<0).sum(),multiple=timing.n.gt(1).sum(),median_days=timing.days.median()))
        if k=="US":continue
        for name,t in both.items():
            g=test(k,name,t,price if k=="P" else growth)
            points.append(g)
            tests.append(dict(series=k,edition=name,**metrics(g)))
            if g.empty:continue
            c=g.dropna(subset=["same_vintage"])
            revisions.append(dict(series=k,edition=name,n=len(g),revised=len(c),changed=c.y.ne(c.same_vintage).sum(),
                     negative=g.negative_new_growth.sum(),downturn=((g.sign==1)&(g.y==1)).sum(),
                     negative_on_downturn=((g.sign==1)&(g.y==1)&g.negative_new_growth.eq(1)).sum()))
            clean=~(((g.origin.dt.year<=2009)&(g.mature.dt.year>=2008))|((g.origin.dt.year<=2021)&(g.mature.dt.year>=2020)))
            subsets.append(dict(series=k,edition=name,**metrics(g[clean])))
    pts=pd.concat(points,ignore_index=True)
    assert (pts.last_train<pts.origin).all()
    out(pd.concat(time,ignore_index=True),"r616/validity.csv")
    out(pd.DataFrame(overlap),"r617/editions.csv")
    out(pd.DataFrame(tests),"r618/transfer.csv")
    out(pts,"r618/predictions.csv")
    out(pd.DataFrame(revisions),"r619/revisions.csv")
    rows=[]
    for k,g in pts.groupby("series"):
        a,b=[g[g.edition.eq(name)].set_index("origin") for name in ["first","final"]]
        dates=a.index.intersection(b.index)
        a=a.loc[dates];b=b.loc[dates]
        rows.append(dict(series=k,n=len(dates),changed=(a.y!=b.y).sum(),mean_abs_forecast=(a.S-b.S).abs().mean(),
                   first_brier=((a.y-a.S)**2).mean(),last_brier=((b.y-b.S)**2).mean()))
    out(pd.DataFrame(rows),"r620/common.csv")
    out(pd.DataFrame(subsets),"r621/no_crises.csv")
if __name__=="__main__":main()
