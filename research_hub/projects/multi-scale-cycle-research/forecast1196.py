"""CONDITIONAL-LEADS 1.0. Do not infer forecast improvement from coefficient significance."""
from project1193 import pd,np,out,controls,axes,Path
from predict956 import nonoverlap
from turn422 import ridge
import gzip
def predicted(g,source,target):
    n=np.searchsorted(g.mature.array.asi8,g.origin.array.asi8,side="left")
    at=np.flatnonzero(n>=60)
    y=g.y.to_numpy(float)
    z=g.iloc[at][["origin","target","h","start","end","mature","shared","y","hold"]].copy()
    z["source"]=source
    z["last"]=g.mature.iloc[n[at]-1].values;z["n_train"]=n[at]
    assert (z["last"]<z.origin).all()
    z["U"]=[y[:n[j]].mean() for j in at]
    z["side"]=np.sign(g[source].to_numpy()[at])
    z["separate"]=nonoverlap(z.assign(origin=z.start.dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end")))
    for name,ctrl in zip(["S","C"],controls(source,target)):
        values=[]
        X=g[ctrl+[source]].to_numpy()
        for j in at:
            i=n[j]
            b=X[:i];avg=b.mean(axis=0);sd=b.std(axis=0);sd[sd<1e-12]=1
            x=(b-avg)/sd;test=(X[j]-avg)/sd
            coef=np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@(y[:i]-y[:i].mean()))
            plus=y[:i].mean()+test@coef
            base=ridge(b[:,:-1],y[:i],X[j,:-1])
            values.append((base,plus,coef[-1]))
        z[[name,name+"x",name+"_coef"]]=np.asarray(values)
    return z
def measure(z):
    y=z.origin.dt.year;t=z.mature.dt.year
    start=z.start.array.asi8;end=z.end.array.asi8
    i,j=np.where(end[:,None]<start[None,:])
    info=dict(n=len(z),independent=z.separate.sum(),years=y.nunique(),plus=sum(z.side>0),minus=sum(z.side<0),first=z.origin.min(),last=z.origin.max())
    enough=len(z)>=60 and y.nunique()>=8 and z.separate.sum()>=20 and min(info["plus"],info["minus"])>=10
    ok=True
    for p in [2,1]:
        suffix="" if p==2 else "_mae"
        err=z[["S","C","U","hold","Sx","Cx"]].sub(z.y,axis=0).abs().pow(p)
        m=err.mean();info.update({a+suffix:b for a,b in m.items()})
        for b in ["S","C"]:
            delta=(err[b]-err[b+"x"]).values
            def gain(q):
                return delta[q].sum()/err.loc[q,b].sum()
            peak=np.argmax(delta[i]+delta[j])
            keep=~np.isin(np.arange(len(z)),[i[peak],j[peak]])
            sub=dict(gain=1-m[b+"x"]/m[b],drop=gain(keep),clean=gain((y>2021)|(t<2020)),separate=gain(z.separate),
                 year=min(gain((y>r)|(t<r)) for r in range(y.min(),t.max()+1)))
            ok &= (p==1 or sub["gain"]>=.01) and min(sub.values())>0 and m[b+"x"]<min(m.U,m.hold)
            info.update({b+"_"+j+suffix:w for j,w in sub.items()})
    return dict(**info,pass_screen=bool(enough and ok),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED")
def run():
    x=pd.read_csv("r1190/inputs.csv");a=pd.read_csv("r1191/outcomes.csv")
    d=x.merge(a,on="origin").dropna(subset=axes+[k+"prior" for k in axes]+["spread","slope","y","hold"])
    for k in ["origin","mature","end","start"]:d[k]=pd.PeriodIndex(d[k],freq="M")
    exposure=pd.read_csv("r1192/coefficients.csv").query("panel=='common' and b=='C'")
    alt=pd.read_csv("r1193/sensitivity.csv")
    scores=[];paths=[];matrix=[]
    for (target,h),g in d.groupby(["target","h"]):
        for src in axes:
            if src==target:continue
            z=predicted(g.sort_values("origin"),src,target)
            r=measure(z)
            paths.append(z)
            meta=dict(source=src,target=target,h=h)
            scores.append(dict(id=f"COND-{src}-{target}-{h}",asset=target,**meta,**r,skill=r["C_gain"]))
            row=exposure[(exposure.source==src)&(exposure.target==target)&(exposure.h==h)].iloc[0]
            v=alt[(alt.source==src)&(alt.target==target)&(alt.h==h)]
            other=v.set_index("subset").effect
            matrix.append(dict(**meta,effect=row.effect,lo=row.family_lo,hi=row.family_hi,
                   both_intervals=bool(row.family_lo*row.family_hi>0 and row.wide_lo*row.wide_hi>0),same=v.same.all(),
                   early=other["old"],late=other["published"],clean=other["clean"],aligned=(z.C_coef*row.effect>0).mean(),
                   n=len(z),independent=r["independent"],S_gain=r["S_gain"],C_gain=r["C_gain"],vs_U=1-r["Cx"]/r["U"],
                   vs_hold=1-r["Cx"]/r["hold"],outcome=r["outcome"]))
    path=Path("r1194/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(pd.concat(paths).to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    report=pd.DataFrame(scores);m=pd.DataFrame(matrix)
    out(report,"r1195/scores.csv");out(m,"r1196/matrix.csv")
    print(report.outcome.value_counts())
    print(m[m.both_intervals|m.outcome.eq("EXPLORATORY")].round(4).to_string(index=False))
if __name__=="__main__":run()
