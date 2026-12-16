"""RATE-AND-INFORMATION 1.0. Test signed rate changes when local equity reacts in the same direction."""
from events1225 import pd,np,out
from turn422 import ridge
from effects959 import indices,variables
from predict956 import nonoverlap,Path
import gzip
keys=["bank","window","h","measure"]
def forecast(g):
    a=g.sort_values("origin")
    s=["r21","v21","stance"]
    c=s+["r5","v5","r63","v63","fx"]
    m=a.mature.to_numpy(dtype="datetime64[ns]");o=a.origin.to_numpy(dtype="datetime64[ns]")
    assert (m[1:]>m[:-1]).all()
    n=np.searchsorted(m,o,side="left")
    ix=np.where(n>=60)[0]
    assert (m[n[ix]-1]<o[ix]).all()
    outlist=[]
    for label in (["return"] if a.h.iloc[0]==1 else ["return","risk"]):
        y=a.y.to_numpy() if label=="return" else np.log(a.rms.to_numpy())
        z=a.iloc[ix][["bank","window","period","origin","end","mature","h","mode","kind","side","near","same"]].copy()
        z["n_train"]=n[ix];z["last"]=pd.to_datetime(m[n[ix]-1]);z["measure"]=label
        z["truth"]=y[ix];z["hold"]=0 if label=="return" else np.log(a.v21.to_numpy()[ix])
        z["separate"]=nonoverlap(z);z["U"]=[y[:n[i]].mean() for i in ix]
        for name,cols in [("S",s),("C",c),("Sx",s+["v1"]),("Cx",c+["v1"])]:
            X=a[cols].to_numpy()
            z[name]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
        outlist.append(z)
    return outlist
def run():
    a=pd.read_csv(".local/event1225.csv",parse_dates=["origin","end","mature"])
    d=pd.concat([r for _,g in a.groupby(["bank","window","h","mode"]) for r in forecast(g)],ignore_index=True)
    path=Path("r1226/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    delays={k:v for k,v in d[d["mode"]=="delay"].groupby(keys)}
    rows=[];checking=[]
    for k,g in d[d["mode"]=="base"].groupby(keys):
        meta=dict(zip(keys,k))
        res=indices(g,delays[k])
        same=sum(g.kind=="together");opposite=sum(g.kind=="opposite")
        if min(same,opposite)<15:res.update(pass_screen=False,outcome="BLOCKED")
        rows.append(dict(**meta,**res,together=same,opposite=opposite))
        for name,v in [("other_dates",g[~g.near]),("near",g[g.near]),("together",g[g.kind=="together"]),("opposite",g[g.kind=="opposite"])]:
            if not len(v):continue
            avg=v[variables].sub(v.truth,axis=0).pow(2).mean()
            checking.append(dict(**meta,sample=name,n=len(v),S_gain=1-avg.Sx/avg.S,C_gain=1-avg.Cx/avg.C,**avg.to_dict()))
    s=pd.DataFrame(rows);t=pd.DataFrame(checking)
    out(s,"r1227/metrics.csv");out(t,"r1228/checks.csv")
    summary=[]
    for (bank,h,m),g in s.groupby(["bank","h","measure"]):
        z=t[(t.bank==bank)&(t.h==h)&(t.measure==m)&(t["sample"]=="other_dates")]
        assert len(z)==len(g)==2
        ok=g.pass_screen.all() and (z[["C_gain","S_gain"]]>0).all().all()
        summary.append(dict(id=f"POLICY-NEWS-{bank}-{h}-{m}",asset="EURUSD",bank=bank,h=h,measure=m,
              n=g.n.min(),independent=g.independent.min(),skill=g.C_gain.min(),high=g.C_gain.max(),
              passes=g.pass_screen.sum(),pass_screen=ok,outcome="BLOCKED" if (g.outcome=="BLOCKED").any() else "EXPLORATORY" if ok else "REJECTED"))
    v=pd.DataFrame(summary)
    out(v,"r1229/scores.csv")
    print(len(d),v.outcome.value_counts(),s[s.pass_screen][keys+["C_gain","S_gain"]])
if __name__=="__main__":run()
