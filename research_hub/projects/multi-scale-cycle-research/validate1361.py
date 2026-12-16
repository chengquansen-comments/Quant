"""PRICE-TO-CREDIT-TIMING 1.0. At a known credit phase, direction of the next reversal is not a forecast."""
from lead1360 import inputs,pd,np,out,nonoverlap
from turn422 import ridge
from update import put
from math import ceil
comparisons=[("Sx","S"),("Cx","C"),("Bx","B"),("Bx","H"),("Bx","half")]
def assemble():
    a=inputs().query("target=='B' & source=='P' & span==13 & h==180").copy()
    a["latest"]=pd.to_datetime(a.latest)
    x=pd.read_csv("r1355/states.csv",parse_dates=["day"]).query("span==13").copy()
    x["since"]=x.day.where(x.turn|(x.initialized&~x.initialized.shift(fill_value=False))).ffill()
    z=pd.read_csv("r1334/inputs.csv",parse_dates=["version"])
    p=x[["day","since"]].merge(z,left_on="day",right_on="version",validate="one_to_one")
    d=a.rename(columns={"target_day":"next_day","through":"mature","prior":"credit","early":"y","source_turn":"turn"})
    d=d.merge(p[["version","since","credit","credit4","credit13","risk","risk13"]].rename(columns={"credit":"level"}),
              left_on="latest",right_on="version",validate="many_to_one").sort_values("origin")
    assert len(d)==len(a) and (d.latest<=d.origin).all() and (d[d.observed].target_side==-d[d.observed].credit).all()
    d["conflict"]=(d.phase!=d.credit).astype(int)
    d["age"]=(d.origin-d.since).dt.days
    d["logage"]=np.log1p(d.age)
    for k in ["turn","watch","y"]:d[k]=d[k].astype(int)
    return d
def paths(d):
    s=["credit","watch","logage","credit13"]
    c=s+["level","credit4","risk","risk13","phase"]
    b=c+["conflict"]
    n=np.searchsorted(d.mature.values,d.origin.values,side="left")
    d["n_train"]=n
    y=d.y.to_numpy()
    d["H"]=[y[:i].mean() if i>=48 else np.nan for i in n]
    d["half"]=.5
    for name,cols in [("S",s),("C",c),("B",b)]:
        for suffix,feat in [("",cols),("x",cols+["turn"])]:
            x=d[feat].to_numpy(float)
            d[name+suffix]=[np.clip(ridge(x[:i],y[:i],x[q]),0,1) if i>=48 else np.nan for q,i in enumerate(n)]
    out(d[["origin","version","mature","turn","phase","credit","watch","age","next_day","low","y","n_train","H","S","C","B","Sx","Cx","Bx"]],"r1361/main.csv")
    return d
def boot(x,L):
    n=len(x);rng=np.random.default_rng(20261216)
    ranges=(np.arange(n)[:,None]+np.arange(L))%n
    width=ceil(n/L)
    rest=n-(width-1)*L
    chunks=x[ranges].sum(axis=1);tail=x[ranges[:,:rest]].sum(axis=1)
    draw=rng.integers(0,n,size=(99999,width))
    sums=chunks[draw[:,:-1]].sum(axis=1)+tail[draw[:,-1]]
    return (1+int((sums>=2*x.sum()).sum()))/100000
def run():
    x=paths(assemble())
    rows=[];cases=[]
    for name,v in [("history",x),("scored",x[x.n_train>=48])]:
        a=v[v.turn.eq(1)]
        f=a[a.y.eq(1)]
        hits=f.drop_duplicates("next_day")
        cases.append(dict(sample=name,n=len(v),turns=len(a),observed=int(a.observed.sum()),hits=len(f),
           same=int(f.phase.eq(f.target_side).sum()),distinct=len(hits),up=int(hits.target_side.gt(0).sum()),down=int(hits.target_side.lt(0).sum())))
        for split in [["conflict"],["phase","credit","watch"]]:
            for k,g in v.groupby(split):
                for signal,q in g.groupby("turn"):
                    rows.append(dict(sample=name,group="_".join(split),**dict(zip(split,k)),turn=signal,n=len(q),
                        events=q.y.sum(),rate=q.y.mean(),unique=q[q.y.eq(1)].next_day.nunique()))
    out(pd.DataFrame(rows),"r1361/strata.csv")
    a=x[x.n_train>=48]
    independent=nonoverlap(a.assign(end=a.mature+pd.Timedelta(days=1)))
    o=a.origin.dt.year;e=a.mature.dt.year
    i,j=np.where(a.mature.values[:,None]<a.origin.values[None,:])
    tests=[];diagnostics=[]
    for model,ref in comparisons:
        base=(a.y-a[ref]).to_numpy()**2;new=(a.y-a[model]).to_numpy()**2
        diff=base-new
        def gain(mask):return diff[mask].sum()/base[mask].sum()
        q=np.argmax(diff[i]+diff[j]);keep=~np.isin(np.arange(len(a)),[i[q],j[q]])
        diagnostics.append(dict(model=model,ref=ref,n=len(a),baseline=base.mean(),brier=new.mean(),gain=gain(o.notna()),
                 trim=gain(keep),clean=gain((o>2021)|(e<2020)),omit=min(gain((o>t)|(e<t)) for t in range(o.min(),e.max()+1)),
                 separate=gain(independent)))
        for l in [6,12]:
            p=boot(diff,l)
            tests.append(dict(model=model,ref=ref,n=len(a),block=l,p=p,adjusted=min(p*1280,1)))
    eligible=all(r["distinct"]>=20 and min(r["up"],r["down"])>=8 for r in cases) and len(a)>=60 and o.nunique()>=8 and independent.sum()>=20
    good=all(r["adjusted"]<=.05 for r in tests) and all(r["gain"]>=.01 and min(r["trim"],r["clean"],r["omit"],r["separate"])>0 for r in diagnostics)
    out(pd.DataFrame(tests),"r1361/tests.csv")
    out(pd.DataFrame(diagnostics),"r1361/diagnostics.csv")
    report=dict(n=len(a),all_rows=len(x),independent=int(independent.sum()),support=cases,skill=float(diagnostics[2]["gain"]),
                tests_ok=sum(t["adjusted"]<=.05 for t in tests),status="BLOCKED" if not eligible else "HISTORICAL_LIMITED" if good else "REJECTED")
    put("r1361/results.json",report)
    print(report)
def match():
    info={}
    for f,g,idx,exact,cols in [("main","independent",["origin"],["version","mature","turn","phase","credit","watch","age","next_day","low","y","n_train"],
                              ["H","S","C","B","Sx","Cx","Bx"]),("tests","independent_tests",["model","ref","block"],["n"],["p"])]:
        def read(k):return pd.read_csv("r1361/"+k+".csv").set_index(idx).sort_index()
        a=read(f);b=read(g)
        assert a.index.equals(b.index) and a.index.is_unique
        assert a[exact].astype(str).equals(b[exact].astype(str))
        assert a[cols].isna().equals(b[cols].isna())
        delta=(a[cols]-b[cols]).abs().max()
        assert (delta<1e-8).all(),delta
        info[f]=dict(n=len(a),maxdiff=delta.to_dict())
    put("r1361/pairs.json",info)
if __name__=="__main__":run();match()
