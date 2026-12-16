"""LOAN-SURVEY-QUANTITY 1.1. Fixed full paths, leave one standards episode or four quarters out."""
from turn422 import pd,np,out,Path
from update import put
ids=["offset","sample","origin"]
fields=["supply","demand","y","hold","U","S","C","Sx","Cx"]
dates=["start","end","mature","last","n_train"]
def main():
    d=pd.read_csv("r1306/paths.csv.gz").query("target=='loans' and h==12").rename(columns={"Ssupply":"S","Csupply":"C"})
    d=d[ids+dates+fields].sort_values(ids).reset_index(drop=True)
    assert (d["last"]<d.origin).all()
    out(d,"r1310/main.csv")
    rows=[]
    for (offset,sample),v in d.groupby(ids[:2]):
        q=pd.PeriodIndex(v.origin,freq="M").asfreq("Q").asi8
        change=np.sign(v.supply).to_numpy()
        first=np.flatnonzero(np.r_[True,(np.diff(q)!=1)|(change[1:]*change[:-1]<=0)])
        y=v.y.to_numpy()
        losses=(v[["S","C","Sx","Cx"]].to_numpy()-y[:,None])**2
        for rule,ix in [("run",first),("year4",np.arange(len(q)))]:
            for j,i in enumerate(ix):
                stop=ix[j+1] if rule=="run" and j+1<len(ix) else len(q) if rule=="run" else np.searchsorted(q,q[i]+4)
                stay=(np.arange(len(q))<i)|(np.arange(len(q))>=stop)
                s,c,u,w=losses[stay].mean(axis=0)
                rows.append(dict(offset=offset,sample=sample,rule=rule,from_month=v.origin.iloc[i],through_month=v.origin.iloc[stop-1],
                        removed=stop-i,S_gain=1-u/s,C_gain=1-w/c))
    a=pd.DataFrame(rows)
    out(a,"r1310/drop.csv")
    g=a.groupby(["offset","sample","rule"]).agg(total=("removed","size"),largest=("removed","max"),
         worst_S=("S_gain","min"),worst_C=("C_gain","min")).reset_index()
    out(g,"r1310/summary.csv")
    m=pd.read_csv("r1307/metrics.csv").query("field=='supply' & target=='loans' & h==12")
    groups=[]
    for offset,z in m.groupby("offset"):
        v=z[z["sample"]=="all"].iloc[0];w=z[z["sample"]=="published"].iloc[0]
        assert (z.independent<20).all() and (z.n<60).all() and z.outcome.eq("BLOCKED").all()
        groups.append(dict(offset=int(offset),n=int(v.n),independent=int(v.independent),published=int(w.n),public_intervals=int(w.independent),
                     C_gain=float(v.C_gain),status="BLOCKED"))
    put("r1310/results.json",dict(n=len(d),diagnostics=len(a),groups=groups))
    print(g.round(5).to_string(index=False))
def match():
    ans={}
    for file,ref,keys,exact,nums in [("main","independent",ids,dates,fields),("drop","independent_drop",ids[:2]+["rule","from_month","through_month"],["removed"],["S_gain","C_gain"])]:
        def read(f):return pd.read_csv("r1310/"+f+".csv").set_index(keys).sort_index()
        x=read(file);z=read(ref)
        assert x.index.is_unique and x.index.equals(z.index)
        assert (x[exact]==z[exact]).all().all()
        dif=(x[nums]-z[nums]).abs()
        assert (dif<1e-7).all().all(),dif.max()
        ans[file]=dict(n=len(x),maxdiff=dif.max().to_dict())
    put("r1310/pairs.json",ans)
if __name__=="__main__":
    main()
    match()
