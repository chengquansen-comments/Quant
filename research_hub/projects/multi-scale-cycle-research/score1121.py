"""MACRO-SPOT-RISK 1.0. Incremental value of an already observed announcement."""
from grid1117 import pd,np,out,groups
from pathlib import Path
from turn422 import ridge
from predict956 import nonoverlap
from effects959 import indices,variables
import gzip
simple=["weekday1","weekday2","weekday3","weekday4","rv288","abs"]
full=simple+["rv12","rv2016","first","move","summer","seasonal"]
keys=["asset","clock","mode","minutes"]
def forecast(d,clock):
    g=d.dropna(subset=["seasonal"]).sort_values("origin")
    m=g.mature.to_numpy(dtype="datetime64[ns]");o=g.origin.to_numpy(dtype="datetime64[ns]")
    assert (m[1:]>=m[:-1]).all() and (o[1:]>o[:-1]).all()
    n=np.searchsorted(m,o,side="left")
    ix=np.flatnonzero(n>=252)
    assert (m[n[ix]-1]<o[ix]).all()
    y=g.truth.to_numpy()
    cols=full+groups[clock]
    X=g[cols].to_numpy(float)
    assert np.isfinite(X).all()
    work=np.column_stack([X,y])
    mu=np.cumsum(work,axis=0)[n[ix]-1]/n[ix,None]
    raw=np.cumsum(work[:,:,None]*work[:,None,:],axis=0)[n[ix]-1]
    cov=raw-mu[:,:,None]*mu[:,None,:]*n[ix,None,None]
    sd=np.sqrt(np.maximum(0.,np.diagonal(cov,axis1=1,axis2=2)/n[ix,None]))
    sd[sd<1e-10]=1.
    gram=cov[:,:-1,:-1]/sd[:,None,:-1]/sd[:,:-1,None]
    cross=cov[:,:-1,-1]/sd[:,:-1]
    obs=(X[ix]-mu[:,:-1])/sd[:,:-1]
    z=g.iloc[ix][keys+["date","stamp","origin","end","mature","truth","rv288","ordinary"]+groups[clock]].copy()
    z["last"]=pd.to_datetime(m[n[ix]-1],utc=True)
    z["n_train"]=n[ix];z["U"]=mu[:,-1];z["hold"]=z.rv288
    for event in groups[clock]:
        z["seen_"+event]=np.cumsum(g[event].to_numpy())[n[ix]-1]
    for label,block in [("S",simple),("C",full)]:
        for omitted in ["none","all"]+groups[clock]:
            fields=block+[k for k in groups[clock] if k!=omitted and omitted!="all"]
            col=[cols.index(j) for j in fields]
            beta=np.linalg.solve(gram[:,col][:,:,col]+4*np.eye(len(col)),cross[:,col,None])[:,:,0]
            est=mu[:,-1]+(obs[:,col]*beta).sum(axis=1)
            for j in [0,len(z)//2,len(z)-1]:
                t=ix[j]
                assert abs(est[j]-ridge(X[:n[t],col],y[:n[t]],X[t,col]))<1e-7
            z[label+"_"+omitted]=est
    return z
def extract(z,k):
    v=z[z["seen_"+k]>=10].copy()
    for name in ["S","C"]:
        v[name]=v[name+"_"+k];v[name+"x"]=v[name+"_none"]
    return v
def diagnostics(v,w):
    v=v.sort_values("origin")
    v=v.assign(separate=nonoverlap(v),side=1,period=v.date,measure="risk")
    w=w.assign(period=w.date)
    # A single binary event has no signed surprise. Test support via its eligible announcement dates.
    r=indices(v,w)
    enough=len(v)>=60 and r["years"]>=8 and r["independent"]>=20
    ok=True
    for name in ["S","C"]:
        ok &= r[name+"_gain"]>=.01 and r[name+"x"]<min(r["U"],r["hold"])
        ok &= all(r[name+"_"+suffix]>0 for suffix in ["drop","year","separate","clean","delay","mae"])
        mae=v[[name+"x","hold","U"]].sub(v.truth,axis=0).abs().mean()
        ok &= mae[name+"x"]<min(mae.U,mae.hold)
    for lab in ["plus","minus","flat","pass_screen","outcome"]:r.pop(lab)
    return r,enough,ok
def run():
    a=pd.read_csv(".local/grid1117.csv")
    for k in ["origin","end","mature","stamp","date"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    d=pd.concat([forecast(g,k[1]) for k,g in a.groupby(keys)],ignore_index=True)
    assert (d["last"]<d.origin).all()
    path=Path("r1118/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    results=[];pairs=[];broad=[]
    for (asset,clock,minutes),s in d.groupby(["asset","clock","minutes"]):
        base=s[s["mode"]=="base"]
        delay=s[s["mode"]=="delay"]
        raw=a[(a.asset==asset)&(a.clock==clock)&(a.minutes==minutes)&(a["mode"]=="base")].set_index("date")
        for event in groups[clock]:
            meta=dict(event=event,asset=asset,clock=clock,minutes=minutes)
            v=extract(base,event);w=extract(delay,event)
            focused=v[v[event]==1]
            r,enough,ok=diagnostics(focused,w[w[event]==1])
            e=v[variables].sub(v.truth,axis=0).pow(2).mean()
            for name in ["C","S"]:
                r[name+"_all"]=1-e[name+"x"]/e[name]
                ok &= r[name+"_all"]>0
                added=(focused[name+"x"]-focused.truth).pow(2).sum()
                absent=(focused[name+"_all"]-focused.truth).pow(2).sum()
                r[name+"_vs_none"]=1-added/absent
            status="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED"
            results.append(dict(**meta,**r,id=f"SPOT-CLOCK-{event}-{asset}-{minutes}",n_all=len(v),skill=r["C_gain"],
                             pass_screen=bool(enough and ok),outcome=status))
            for row in focused.itertuples():
                dates=[row.date-pd.Timedelta(weeks=h) for h in range(1,5)]
                control=raw.reindex(dates)
                control=control[control.ordinary.eq(True)&control.truth.notna()]
                if control.empty:continue
                pairs.append(dict(**meta,date=row.date,n=len(control),before=raw.at[row.date,"abs"],base_abs=control["abs"].mean(),
                    risk=row.truth,reference=control.truth.mean(),difference=row.truth-control.truth.mean(),
                    matured=int((control.mature<row.origin).sum())))
            broad.append(dict(**meta,n=len(v),events=len(focused),S_all=r["S_all"],C_all=r["C_all"]))
    t=pd.DataFrame(results);p=pd.DataFrame(pairs)
    out(t,"r1119/scores.csv");out(pd.DataFrame(broad),"r1119/workdays.csv")
    out(p,"r1120/matches.csv")
    out(p.groupby(["event","asset","minutes"]).agg(n=("date","size"),median=("difference","median"),avg=("difference","mean"),
                    higher=("difference",lambda x:(x>0).sum())).reset_index(),"r1120/comparison.csv")
    out(t.groupby(["event","outcome"]).size().rename("tests").reset_index(),"r1121/coverage.csv")
    print(len(d),t.outcome.value_counts())
    print(t[t.pass_screen][["id","n","S_gain","C_gain","C_all"]].round(5).to_string(index=False))
if __name__=="__main__":run()
