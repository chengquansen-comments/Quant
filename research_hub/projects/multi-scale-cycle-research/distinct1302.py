"""DISTINCT-LEADS 1.0. All interval predictions are issued at the original cutoff."""
from distinct1299 import pd,np,out,Path,axes,edges,joined
from forecast1196 import predicted,measure,nonoverlap,gzip
def score(z):
    rep=measure(z)
    long=z.assign(origin=(z.origin+1).dt.to_timestamp(),end=z.end.dt.to_timestamp(how="end"))
    keep=nonoverlap(long)
    i,j=np.where(z.end.array.asi8[:,None]<=z.origin.array.asi8[None,:])
    rep["full_span"]=int(keep.sum())
    passed=rep["pass_screen"]
    for p in [2,1]:
        suffix="" if p==2 else "_abs"
        error=z[["S","Sx","C","Cx"]].sub(z.y,axis=0).abs().pow(p)
        zero=z.y.abs().pow(p).mean()
        rep["zero"+suffix]=zero
        for b in ["S","C"]:
            delta=(error[b]-error[b+"x"]).to_numpy()
            u=np.argmax(delta[i]+delta[j])
            m=~np.isin(np.arange(len(z)),[i[u],j[u]])
            trim=delta[m].sum()/error.loc[m,b].sum()
            full=delta[keep].sum()/error.loc[keep,b].sum()
            rep[b+"_full"+suffix]=full
            rep[b+"_trim_full"+suffix]=trim
            passed &= error[b+"x"].mean()<zero and trim>0 and full>0
    enough=rep["outcome"]!="BLOCKED" and keep.sum()>=20
    rep["pass_screen"]=passed and enough
    rep["outcome"]="BLOCKED" if not enough else "EXPLORATORY" if passed else "REJECTED"
    return rep
def compare(paths):
    old=pd.read_csv("r1194/paths.csv.gz")
    old.origin=pd.PeriodIndex(old.origin,freq="M")
    d=paths.query("timing=='fast' & sample=='all'")
    keys=["source","target","origin"]
    cols=["S","Sx","C","Cx","U"]
    rows=[]
    for h,l in edges.items():
        a=old[old.h.eq(h)].set_index(keys)[cols]
        b=old[old.h.eq(l)].set_index(keys)[cols] if l else 0
        diff=(a-b).dropna().add_suffix("_diff")
        v=d[d.h==h].set_index(keys).join(diff,how="inner",validate="one_to_one").reset_index()
        if h==1:
            assert len(v)==len(a)==len(d[d.h==h])
            assert max((v[k]-v[k+"_diff"]).abs().max() for k in cols)<1e-8
        for (s,t),g in v.groupby(keys[:2]):
            for k in cols:
                x=g[k]-g.y;z=g[k+"_diff"]-g.y
                rows.append(dict(source=s,target=t,h=h,model=k,n=len(g),direct=x.pow(2).mean(),
                  difference=z.pow(2).mean(),improvement=1-x.pow(2).sum()/z.pow(2).sum(),max_gap=(x-z).abs().max()))
    out(pd.DataFrame(rows),"r1302/compare.csv")
def run():
    data=joined()
    rows=[];paths=[]
    for timing in ["fast","late"]:
        ready=data.assign(y=data[timing],mature=data[timing+"_due"]).dropna(subset=["y"])
        for (k,h),d in ready.groupby(["target","h"]):
            for sample,v in [("all",d),("published",d[d.history=="published"])]:
                for j in axes:
                    if j==k:continue
                    z=predicted(v.sort_values("origin"),j,k)
                    z["timing"]=timing;z["sample"]=sample
                    paths.append(z)
                    rows.append(dict(source=j,target=k,h=h,timing=timing,sample=sample,**score(z)))
    p=pd.concat(paths,ignore_index=True)
    path=Path("r1300/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(p.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    a=pd.DataFrame(rows)
    out(a,"r1301/metrics.csv")
    report=[]
    for (j,k,h),g in a[a.h!=1].groupby(["source","target","h"]):
        assert len(g)==4
        v=g[(g.timing=="fast")&(g["sample"]=="all")].iloc[0]
        eligible=g.outcome.ne("BLOCKED").all()
        ok=g.pass_screen.all()
        report.append(dict(id=f"SEGMENT-{j}-{k}-{h}",asset=k,source=j,target=k,h=h,n=v.n,independent=v.full_span,
              published_min=g.n.min(),minimum=g.full_span.min(),skill=v.C_gain,simple=v.S_gain,
              passed=g.pass_screen.sum(),pass_screen=ok,outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED"))
    s=pd.DataFrame(report)
    out(s,"r1301/scores.csv")
    print(s.outcome.value_counts(),len(p),a.groupby(["sample","timing"]).pass_screen.sum())
    compare(p)
if __name__=="__main__":run()
