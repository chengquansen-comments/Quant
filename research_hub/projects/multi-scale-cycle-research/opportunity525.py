"""Event-level matched cohorts. No estimated allocation decision."""
from sequence518 import pairs,inputs,confirm,both,pd,np,out,Path
from month437 import data
from long436 import assets
from get498 import p,zipfile,io
from update import read,put
bands=dict(I=0,P=0,M=.1,C=.1)
def age(series):
    n=0;prev=0;values=[]
    for v in series:
        n=(n+1 if v==prev else 1) if v else 0
        prev=v
        values.append(0 if n==0 else 1 if n<=3 else 2 if n<=12 else 3)
    return np.array(values)
def opportunity(x,state,ev,a,b):
    known=state[b[0]]
    sign=1 if b[1]=="+" else -1
    length=age(known)
    continuous,_=both(x,a,b)
    possible=[j for j in range(len(x)-6) if known[j] and continuous[j:j+7].all()]
    hit={i:int(any(i<k<=i+6 for k in ev[b])) for i in possible}
    rows=[]
    for j in ev[a]:
        if j not in possible:continue
        controls=[i for i in possible if i+6<j and not i in ev[a] and known[i]==known[j] and length[i]==length[j]]
        # Earliest controls first, no overlapping 6-month forward windows.
        separate=[]
        for t in controls:
            if not separate or t>=separate[-1]+6:separate.append(t)
        rows.append(dict(source=a,target=b,origin=x.index[j],at_risk=known[j]==-sign,
              duration=length[j],event=hit[j],n_control=len(controls),
              prior=np.mean([hit[t] for t in controls]) if controls else None,
              n_separate=len(separate),prior_separate=np.mean([hit[t] for t in separate]) if separate else None,
              first=next((x.index[t] for t in ev[b] if j<t<=j+6),None)))
    return rows
def placebo(x,state,ev,a,b):
    valid,_=both(x,a,b)
    eligible=np.array([valid[j:j+7].all() if j+6<len(x) else False for j in range(len(x))])
    output=[]
    seq=np.flatnonzero(valid)
    for run in np.split(seq,np.where(np.diff(seq)>1)[0]+1):
        if len(run)<25:continue
        hits=np.array([int(any(j<u<=j+6 for u in ev[b])) for j in run])
        active=np.array([j in ev[a] for j in run])
        side=state[b[0]][run]==(-1 if b[1]=="+" else 1)
        mask=eligible[run]&side
        if not (active&mask).any():continue
        used=set()
        for shift in [0]+[s*d for d in range(12,len(run),12) for s in (1,-1)]:
            if shift%len(run) in used:continue
            used.add(shift%len(run))
            flag=np.roll(active,shift)
            m1=mask&flag
            m0=mask&~flag
            if not m1.any() or not m0.any():continue
            output.append(dict(source=a,target=b,begin=x.index[run[0]],end=x.index[run[-1]],shift=shift,
                n=m1.sum(),hits=hits[m1].sum(),diff=hits[m1].mean()-hits[m0].mean()))
    return output
def summarize(z):
    stats=[]
    for (a,b,r),g in z.groupby(["source","target","at_risk"]):
        for name,d in [("all",g),("ex_crises",g[~(((g.origin+6).dt.year>=2008)&(g.origin.dt.year<=2009)|
                                                       ((g.origin+6).dt.year>=2020)&(g.origin.dt.year<=2021))])]:
            e=d.dropna(subset=["prior"])
            gap=e.event-e.prior
            diff=e.event-e.prior_separate
            stats.append(dict(source=a,target=b,at_risk=r,sample=name,n=len(d),hits=int(d.event.sum()),
                unique_first=d["first"].nunique(),matched=len(e),years=e.origin.dt.year.nunique(),actual=e.event.mean(),
                baseline=e.prior.mean(),gap=gap.mean(),drop_best=gap.drop(gap.nlargest(1).index).mean(),separated_gap=diff.mean(),
                outcome="BLOCKED" if len(e)<30 or e.origin.dt.year.nunique()<10 else "DESCRIPTIVE"))
    return pd.DataFrame(stats)
def market():
    m=assets()[["market","Chips","Banks","Oil","Gold"]]
    gain=m.rolling(3).sum().shift(-3)*100
    with zipfile.ZipFile(p) as z:lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    daily=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    daily.index=pd.to_datetime(daily.index.astype(str),format="%Y%m%d")
    r=np.log1p((daily["Mkt-RF"]+daily.RF)/100)
    g=r.pow(2).groupby(r.index.to_period("M")).agg(["sum","count"]).rolling(3).sum().shift(-3)
    gain["market_rms"]=100*np.sqrt(g["sum"]/g["count"])
    return gain
def transmission(x,state,ev):
    z=market().reindex(x.index)
    z["production"]=x.I.shift(-5)
    z["inflation"]=data().infl.reindex(x.index).shift(-5)
    records=[]
    for source,events in ev.items():
        seq=state[source[0]]
        for k in z:
            y=z[k]
            for t in events:
                if t+5>=len(x) or not np.isfinite(y.iloc[t]):continue
                idx=[i for i in range(1,t-5) if seq[i-1]==seq[t-1] and seq[i]==seq[i-1]
                      and np.isfinite(x[source[0]].iloc[i]) and np.isfinite(y.iloc[i])]
                if len(idx)<12:continue
                assert idx[-1]+5<t
                records.append(dict(source=source,asset=k,origin=x.index[t],n_old=len(idx),last=x.index[idx[-1]]+5,
                     event=y.iloc[t],mean=y.iloc[idx].mean(),delta=y.iloc[t]-y.iloc[idx].mean()))
    example=pd.DataFrame(records)
    for i,cols in [(522,["market","Chips","Banks","Oil","Gold"]),(523,["market_rms"]),(524,["production","inflation"])]:
        group=example[example.asset.isin(cols)].copy()
        summary=[]
        for (source,k),v in group.groupby(["source","asset"]):
            d=v.delta
            keep=d.drop(d.abs().nlargest(2).index)
            summary.append(dict(source=source,asset=k,n=len(d),years=v.origin.dt.year.nunique(),
                event=v.event.mean(),control=v["mean"].mean(),mean=d.mean(),median=d.median(),
                trim=keep.mean(),positive=d.gt(0).sum(),first=v.origin.min(),last=v.origin.max()))
        out(pd.DataFrame(summary),f"r{i}/effects.csv")
        out(group,f"r{i}/origins.csv")
def snapshot(x):
    rows=[]
    for k in x:
        for eps in ([0,.1,.25] if k in "IP" else [0,.05,.1,.25]):
            v=bands.copy();v[k]=eps
            s,e=confirm(x,v)
            rows.append(dict(key=k,threshold=eps,known=x.index[-1],observed=x.index[-1]-2,
               latest=x[k].iloc[-1],prior=x[k].iloc[-2],confirmed=s[k][-1]))
    out(pd.DataFrame(rows),"r525/clock.csv")
if __name__=="__main__":
    x=inputs()
    state,ev=confirm(x,bands)
    points=pd.DataFrame(sum([opportunity(x,state,ev,a,b) for a,b in pairs],[]))
    out(points,"r519/events.csv")
    out(summarize(points),"r520/condition.csv")
    out(pd.DataFrame(sum([placebo(x,state,ev,a,b) for a,b in pairs],[])),"r521/placebo.csv")
    transmission(x,state,ev)
    snapshot(x)
