"""US-MONEY-PRICE 1.0. Two direction-specific target risk sets and seasonal rotations."""
from quantity743 import quarterly_m2,load,out,pd,np,product,bands,qend,events
from components655 import annual
split=pd.Period("1999Q2")
def data():
    p=load()[1]
    m=quarterly_m2()
    frames={}
    for lag in [1,2]:
        rows=[]
        for t in pd.period_range("1971Q2",qend,freq="Q"):
            e=t-lag
            row=dict(q=t)
            for k,x in [("M",m),("P",p)]:
                v=x[t].reindex(pd.period_range(e-5,e,freq="Q"))
                row[k]=annual(v,e,k)-annual(v,e-1,k) if (v>0).all() else np.nan
            rows.append(row)
        f=pd.DataFrame(rows).set_index("q")
        frames[lag]=f.where(f.notna().all(axis=1),axis=0)
    return frames
def status(raw,lag,band):
    z=events(raw,lag,band)
    x=raw.copy()
    for k in ["M","P"]:
        t=z[z.k==k].set_index("q")
        x[k+"sign"]=t.phase
        x[k+"age"]=((t.age-1)//2).clip(upper=2)
        x[k+"turn"]=t.turn
        x[k+"alert"]=t.phase*t.turn.astype(int)
    return x
def records(x,source,target,lag):
    h=lag+5
    rows=[]
    for i,t in enumerate(x.index):
        phase=int(x[target+"sign"].iloc[i])
        if not phase:continue
        sign=-phase
        bucket=int(x[target+"age"].iloc[i])
        w=x.iloc[i+1:i+h+1]
        ok=len(w)==h and w.M.notna().all()
        v=w[w[target+"turn"]]
        first=v.index.min() if ok and len(v) else None
        econ=first-lag-1 if first else None
        if first:assert x.at[first,target+"sign"]==sign
        timing=("short" if len(w)<h else "gap") if not ok else ("none" if first is None else
                  "early" if econ>t else "same" if econ==t else "late")
        signal=int(x.at[t,source+"alert"])
        hit=int(timing=="early")
        controls=[]
        if ok and signal==sign:
            for a in rows:
                if not (a["valid"] and a["origin"]+h<t and a["side"]==sign and a["bucket"]==bucket and not a["trigger"]):continue
                if controls and controls[-1]["origin"]+h>a["origin"]:continue
                controls.append(a)
        rows.append(dict(origin=t,side=sign,bucket=bucket,source=source,signal=signal,trigger=signal==sign,
             valid=ok,timing=timing,report=first,economic=econ,lead=econ.ordinal-t.ordinal if econ else None,hit=hit,
             n_prior=len(controls),base=np.mean([a["hit"] for a in controls]) if controls else None,
             last_control=controls[-1]["origin"]+h if controls else None))
    return pd.DataFrame(rows)
def placebo(x,z,tag,band,lag):
    result=[]
    mask=x.M.notna().to_numpy()
    obs=np.flatnonzero(mask)
    z=z[z.valid].set_index("origin")
    for run in np.split(obs,np.where(np.diff(obs)>1)[0]+1):
        n=len(run)//4*4
        if n<12:continue
        d=x.iloc[run[:n]]
        y=z.reindex(d.index)
        target=y.side.to_numpy()
        hits=y.hit.to_numpy()
        ages=y.bucket.to_numpy()
        # First and last confirmed labels must themselves belong to the uninterrupted window.
        risk=(np.arange(n)+lag+5<n)&np.isfinite(hits)
        for shift in range(0,n,4):
            alert=np.roll(d.Malert.values,shift)
            active=(alert==target)&risk
            dif=[]
            for j in np.flatnonzero(active):
                match=risk&~active&(target==target[j])&(ages==ages[j])
                if match.any():dif.append(hits[j]-hits[match].mean())
            result.append(dict(tag=tag,lag=lag,band=band,start=d.index.min(),end=d.index.max(),shift=shift,
                    signals=active.sum(),hits=hits[active].sum(),paired=len(dif),advantage=np.mean(dif) if dif else None))
    return result
def run():
    source_data=data()
    support=[];placebos=[];totals=[];book=[]
    previous=pd.read_csv("r743/turns.csv")
    for lag,band in product([2,1],bands):
        f=source_data[lag]
        for tag,part in [("all",f),("earlier",f[f.index<split]),("later",f[f.index>=split])]:
            a=status(part,lag,band)
            for k,t in [("M","P"),("P","M")]:
                signals=a[k+"alert"]
                old=previous[(previous.sector=="HH")&(previous.band==band)&(previous.lag==lag)&(previous.k==k)]
                common=len(set(old.q)&set(map(str,a.index[signals!=0]))) if tag=="later" else None
                support.append(dict(tag=tag,band=band,lag=lag,k=k,n=len(a),gaps=a[k].isna().sum(),
                    up=(signals==1).sum(),down=(signals==-1).sum(),years=a[signals!=0].index.year.nunique(),
                    shared_with_R743=common,prior=len(old) if tag=="later" else None))
                z=records(a,k,t,lag)
                if k=="M":placebos+=placebo(a,z,tag,band,lag)
                g=z[z.trigger].copy()
                book.append(g.assign(tag=tag,lag=lag,band=band))
                for sign in [-1,1,0]:
                    y=g if not sign else g[g.side==sign]
                    u=y[y.valid]
                    h=u[u.hit==1]
                    good=u.dropna(subset=["base"])
                    totals.append(dict(source=k,tag=tag,band=band,lag=lag,side=sign,n=len(y),valid=len(u),
                         early=len(h),distinct=h.economic.nunique(),same=u.timing.eq("same").sum(),late=u.timing.eq("late").sum(),
                         absent=u.timing.eq("none").sum(),controls=len(good),paired_hits=good.hit.sum(),
                         prior=good.base.mean(),diff=(good.hit-good.base).mean(),
                         median_lead=h.lead.median() if len(h) else None))
    out(pd.DataFrame(support),"r749/support.csv")
    for n,k in [(750,"M"),(751,"P")]:
        g=pd.DataFrame(totals)
        out(g[g.source==k],f"r{n}/counts.csv")
        v=pd.concat(book,ignore_index=True)
        out(v[v.source==k],f"r{n}/signals.csv")
    z=pd.DataFrame(placebos)
    out(z,"r752/roll.csv")
    rows=[]
    for (tag,lag,band,t),v in z.groupby(["tag","lag","band","start"]):
        actual=v.loc[v["shift"]==0,"advantage"].iloc[0]
        p=v[v["shift"]!=0].advantage.dropna()
        rows.append(dict(tag=tag,lag=lag,band=band,start=t,actual=actual,n=len(p),
                   at_least=(p>=actual).sum() if np.isfinite(actual) else None,avg=p.mean()))
    out(pd.DataFrame(rows),"r752/rotation.csv")
if __name__=="__main__":run()
