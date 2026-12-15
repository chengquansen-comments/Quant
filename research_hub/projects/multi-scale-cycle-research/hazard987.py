"""Quarter-end information. Test conditional probabilities for report and economic lead separately."""
from hazard983 import ids,pd,np,out,names
from turn422 import ridge
from pathlib import Path
import gzip
group=ids+["target","h","mode"]
metrics=["S","C","Sx","Cx","U"]
def cols(k):return [k,k+"phase",k+"age",k+"aligned"]
def predict(d,key,source):
    target=key[3]
    x=d.assign(v=d[source]*d.phase,w=d[source+"phase"]*d.phase)
    s=cols(target)
    c=s+sum([cols(k) for k in names if k not in (source,target)],[])
    extra=[source,source+"phase","v","w"]
    X=x[c+extra].to_numpy(float)
    y=x.y.to_numpy(float)
    ix=x.origin.array.asi8
    m=x.mature.array.asi8
    n=np.searchsorted(m,ix,side="left")
    pos=np.r_[0,y.cumsum()][n]
    at=np.flatnonzero((n>=24)&(pos>=3)&(n-pos>=3))
    if not len(at):return None
    test=x.iloc[at][group+["origin","mature","phase","y","report","economic","lead"]].copy()
    test["source"]=source
    test["last"]=x.mature.iloc[n[at]-1].values
    test["n_train"]=n[at]
    assert (test["last"]<test.origin).all()
    test["U"]=pos[at]/n[at]
    for name,idx in zip(metrics[:4],[list(range(4)),list(range(12)),[0,1,2,3,12,13,14,15],list(range(16))]):
        data=X[:,idx]
        test[name]=np.clip([ridge(data[:n[i]],y[:n[i]],data[i]) for i in at],.01,.99)
    return test
def score(t,k):
    info=dict(zip(group+["source"],k))
    y=t.y.to_numpy()
    base=t[metrics].to_numpy()
    err=(base-y[:,None])**2
    orig=t.origin.array.asi8
    yr=t.origin.dt.year.to_numpy()
    end=t.mature.dt.year.to_numpy()
    rid=t.report.fillna("none").to_numpy()
    events=np.unique(rid[y==1])
    distinct=np.zeros(len(t),bool)
    last=-1
    for j,q in enumerate(orig):
        if last<=q:
            last=q+k[4];distinct[j]=True
    pos=t[t.y==1]
    up=pos[pos.phase==-1].report.nunique()
    down=pos[pos.phase==1].report.nunique()
    assert up+down==len(events)
    support=(len(t)>=60 and np.unique(yr).size>=8 and distinct.sum()>=20 and min(y.sum(),len(y)-y.sum())>=15 and
               len(events)>=10 and min(up,down)>=4)
    stats=dict(n=len(t),events=len(events),up=up,down=down,yes=y.sum(),independent=distinct.sum(),years=np.unique(yr).size,
          first=t.origin.iloc[0],last=t.origin.iloc[-1],**dict(zip(metrics,err.mean(axis=0))))
    ok=True
    annual=[(yr>r)|(end<r) for r in range(yr.min(),end.max()+1)]
    clean=(yr>2021)|(end<2020)
    for j,b in enumerate(["S","C"]):
        delta=err[:,j]-err[:,j+2]
        def pct(mask):
            div=err[mask,j].sum()
            return delta[mask].sum()/div if div else np.nan
        influence=np.array([delta[(rid==u)&(y==1)].sum() for u in events])
        removed=events[np.argsort(-influence,kind="stable")[:2]]
        keep=~np.isin(rid,removed)
        gain=pct(np.ones(len(y),bool))
        diag=dict(drop=pct(keep) if len(removed)==2 else np.nan,clean=pct(clean),separate=pct(distinct),
                  omit=min((pct(a) for a in annual if a.any()),default=np.nan))
        stats.update({b+"_"+n:v for n,v in dict(gain=gain,**diag).items()})
        ok &= gain>=.01 and all(v>0 for v in diag.values()) and stats[b+"x"]<min(.25,stats["U"])
    audit=[]
    for j,m in enumerate(metrics):
        alarm=base[:,j]>.5
        for side in [0,1,-1]:
            use=np.ones(len(y),bool) if not side else t.phase.to_numpy()==-side
            if not use.any():continue
            yes=use&(y==1)
            audit.append(dict(**info,model=m,turn=side,n=use.sum(),p=base[use,j].mean(),frequency=y[use].mean(),brier=err[use,j].mean(),
               tp=sum(yes&alarm),tn=sum(use&~alarm&~yes),fp=sum(use&alarm&~yes),fn=sum(yes&~alarm),
               hits=len(np.unique(rid[yes&alarm])),events=len(np.unique(rid[yes]))))
    return dict(**info,**stats,support=support,stable=ok,pass_screen=ok and support),audit
def run():
    y=pd.read_csv("r983/labels.csv")
    x=pd.read_csv("r982/origins.csv")
    z=y.merge(x,on=ids+["origin"],validate="many_to_one")
    for k in ["origin","mature"]:z[k]=pd.PeriodIndex(z[k],freq="Q")
    arr=[];scores=[];cal=[];missing=[]
    for k,d in z.groupby(group):
        assert d.origin.is_monotonic_increasing and d.origin.is_unique
        for source in names:
            if source==k[3]:continue
            t=predict(d,k,source)
            if t is None:
                missing.append(dict(zip(group+["source"],k+(source,))))
                continue
            info,audit=score(t,k+(source,))
            scores.append(info);cal.extend(audit);arr.append(t)
    s=pd.DataFrame(scores)
    v=pd.concat(arr,ignore_index=True)
    out(s,"r984/grid.csv")
    out(pd.DataFrame(missing,columns=group+["source"]),"r984/no_path.csv")
    Path("r984/origins.csv.gz").write_bytes(gzip.compress(v.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(pd.DataFrame(cal),"r985/calibration.csv")
    k=ids+["target","h","source","origin"]
    joint=v[v["mode"]=="early"].merge(v[v["mode"]=="report"],on=k,suffixes=("","_r"),validate="one_to_one")
    rows=[]
    for key,a in joint.groupby(k[:-1]):
        meta=dict(zip(k[:-1],key))
        for extra,kind in [("","early"),("_r","report")]:
            err=(a[[m+extra for m in metrics]].to_numpy()-a["y"+extra].to_numpy()[:,None])**2
            m=err.mean(axis=0)
            yes=a["y"+extra]==1
            hits=yes&(a["Cx"+extra]>.5)
            meta.update({kind+"_"+lab:val for lab,val in dict(n=len(a),positive=yes.sum(),events=a.loc[yes,"report"+extra].nunique(),
                   hits=hits.sum(),unique_hits=a.loc[hits,"report"+extra].nunique(),S_gain=1-m[2]/m[0],C_gain=1-m[3]/m[1]).items()})
        meta.update(both=((a.y==1)&(a.y_r==1)).sum(),past=(a.lead_r<0).sum(),same=(a.lead_r==0).sum())
        rows.append(meta)
    out(pd.DataFrame(rows),"r986/common.csv")
    g=s[(s.lag==2)&(s.band==0)].copy()
    keep=[]
    for r in g.itertuples():
        other=s[(s.sector==r.sector)&(s.target==r.target)&(s.source==r.source)&(s.h==r.h)&(s["mode"]==r.mode)]
        keep.append(len(other)==6 and (other[["S_gain","C_gain"]]>0).all().all())
    g["robust"]=keep;g["skill"]=g.C_gain;g["asset"]=g.target
    g["id"]="QHAZ-"+g.sector+"-"+g.source+"-"+g.target+"-"+g.h.astype(str)+"-"+g["mode"]
    g["pass_screen"]=g.pass_screen&g.robust&(g["mode"]=="early")
    g["outcome"]=np.where(~g.support,"BLOCKED",np.where(g.pass_screen,"EXPLORATORY","REJECTED"))
    out(g,"r987/scores.csv")
    print(len(s),len(missing),len(v),len(joint))
    print(g.groupby(["sector","mode","outcome"]).size())
    print(s[s.pass_screen][group+["source","n","C_gain","S_gain"]].to_string(index=False))
if __name__=="__main__":run()
