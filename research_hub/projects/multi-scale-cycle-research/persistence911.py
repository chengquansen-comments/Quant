"""US-RELEASE-STABILITY 1.0, one observation checked in four distinct monthly editions."""
from get485 import root
from turn422 import pd,np,Path,out,hashlib
from update import read
axes=("ipt","pcpi","pcpix")
lags=[1,2,4,13]
def points(k,w):
    # w ends on the month being classified; latest three readings, old to new.
    x=100*np.log(w.to_numpy(dtype=float))
    current=x[3:]-x[:-3]
    return np.round(current[-3:] if k=="ipt" else current[3:]-current[:-3],10)
def direction(x):
    a,b,c=np.sign(x)
    return int(c) if a==b==-c and c else 0
def measure(k):
    meta=read("r485/inputs.json")[k]
    p=root/meta["source"]
    assert hashlib.sha256(p.read_bytes()).hexdigest()==meta["sha256"]
    x=pd.read_excel(p,index_col=0)
    x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
    dates=pd.period_range(meta["start"],meta["last"],freq="M")
    assert list(x)==[k.upper()+str(t.year%100).zfill(2)+"M"+str(t.month) for t in dates]
    x.columns=dates
    rows=[]
    for t in dates:
        assert x[t].last_valid_index()<t or x[t].isna().all()
        e=t-1
        row=dict(axis=k,month=e,origin=t,mature=e+13)
        for h in lags:
            if e+h not in dates:continue
            values=x.loc[e-8:e,e+h]
            if len(values)<9 or not values.gt(0).all():continue
            vals=points(k,values)
            row[f"turn{h}"]=direction(vals)
            for j,v in enumerate(vals):row[f"v{h}_{j}"]=v
        if "turn1" in row:
            levels=x.loc[e-12:e,t]
            row["risk"]=np.sqrt(np.mean((100*np.diff(np.log(levels.to_numpy())))**2)) if len(levels)==13 and levels.gt(0).all() else None
            if t-1 in dates:
                prev=x.loc[e-9:e-1,t-1]
                if len(prev)==9 and prev.gt(0).all():
                    row["old_change"]=abs(row["v1_1"]-points(k,prev)[-1])
        if t+1 in dates:
            later=x.loc[e-7:e+1,t+1]
            if len(later)==9 and later.gt(0).all():row["next"]=points(k,later)[-1]
        rows.append(row)
    return pd.DataFrame(rows)
def common():
    z=pd.concat([measure(k) for k in axes],ignore_index=True)
    out(z,"r909/releases.csv")
    rows=[]
    for k,x in z.groupby("axis"):
        for h in lags:
            a=x.dropna(subset=[f"turn{h}"])
            rows.append(dict(axis=k,h=h,n=len(a),up=a[f"turn{h}"].eq(1).sum(),down=a[f"turn{h}"].eq(-1).sum(),
                first=a.month.min(),last=a.month.max()))
    out(pd.DataFrame(rows),"r909/coverage.csv")
    return z
def compare(z):
    d=z.dropna(subset=["turn1","turn2","turn4","turn13"]).copy()
    d["joint"]=d.turn1.where(d.turn1==d.turn2,0)
    entries=[];changes=[]
    common=set.intersection(*(set(d[d.axis==k].month) for k in axes))
    for k,x in d.groupby("axis"):
        for label,b in [("all",x),("pre00",x[x.origin.dt.year<2000]),("post00",x[x.origin.dt.year>=2000]),
                 ("pre15",x[x.origin.dt.year<2015]),("post15",x[x.origin.dt.year>=2015]),
                 ("same",x[x.month.isin(common)]),("clean",x[(x.mature.dt.year<2020)|(x.origin.dt.year>2021)])]:
            if b.empty:continue
            for field,extra in [("turn1",0),("turn2",1),("turn4",3),("joint",1)]:
                for s in [1,-1,0]:
                    target=b.turn13.eq(s) if s else b.turn13.ne(0)
                    alerts=b[field].eq(s) if s else b[field].ne(0)
                    ok=alerts&b[field].eq(b.turn13)
                    entries.append(dict(axis=k,sample=label,field=field,sign=s,wait=extra,n=len(b),
                          alerts=alerts.sum(),target=target.sum(),match=ok.sum(),miss=target.sum()-ok.sum(),false=alerts.sum()-ok.sum(),
                          precision=ok.sum()/alerts.sum() if alerts.sum() else None,
                          recall=ok.sum()/target.sum() if target.sum() else None))
            f=b[b.turn1.ne(0)&b.turn1.ne(b.turn13)]
            old=(((f.v13_0*f.turn1)>=0)|((f.v13_1*f.turn1)>=0))
            new=(f.v13_2*f.turn1)<=0
            assert (old|new).all()
            changes.append(dict(axis=k,sample=label,n=len(f),old_only=(old&~new).sum(),latest_only=(new&~old).sum(),
                    both=(old&new).sum(),opposite=(f.turn1*f.turn13<0).sum()))
    out(pd.DataFrame(entries),"r910/calendar.csv")
    out(pd.DataFrame(changes),"r911/reasons.csv")
if __name__=="__main__":compare(common())
