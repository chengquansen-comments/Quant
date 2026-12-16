"""Quarterly reforecasts clustered by the same target calendar year."""
from turn422 import pd,np,out
from update import put
from math import ceil
keys=["period","year","method"]
exact=["origin","mature","last","n_train"]
numbers=["y","U","zero","hold","seasonal","S","C","Sx","Cx"]
def test(z,series,L):
    a=series.groupby(z.year).agg(["sum","size"])
    n=len(a)
    seed=np.random.default_rng(20261216)
    counter=0
    for i in range(0,99999,3000):
        blocks=seed.integers(0,n,size=(min(3000,99999-i),ceil(n/L)))
        ix=(blocks[:,:,None]+np.arange(L))%n
        chosen=ix.reshape(len(blocks),-1)[:,:n]
        score=a["sum"].to_numpy()[chosen].sum(axis=1)/a["size"].to_numpy()[chosen].sum(axis=1)
        counter+=int((score>=2*series.mean()).sum())
    return (counter+1)/100000
def run():
    x=pd.read_csv("r1530/paths.csv.gz").query("axis=='RGDP' & h==2")
    out(x[keys+exact+numbers],"r1534/main.csv")
    z=x[x.method=="within"].sort_values("origin")
    loss=(z[numbers[1:]].sub(z.y,axis=0))**2
    tests=[]
    for b in ["S","C"]:
        for ref in [b,"U","zero","hold","seasonal"]:
            gap=loss[ref]-loss[b+"x"]
            for length in [1,2]:
                raw=test(z,gap,length)
                tests.append(dict(model=b+"x",ref=ref,block=length,n=len(z),p=raw,adjusted=min(1,raw*240)))
    t=pd.DataFrame(tests)
    out(t,"r1534/tests.csv")
    m=pd.read_csv("r1531/metrics.csv").query("axis=='RGDP' & h==2")
    v=m[m.method=="within"].iloc[0]
    assert len(m)==2 and m.support.all() and not m.passed.any()
    assert len(z)==v.n and z.year.nunique()==v.years
    report=dict(n=len(z),all_rows=len(x),years=int(v.years),independent=int(v.independent),skill=float(v.C_gain),
        status="REJECTED",tests=len(t),passed=int(t.adjusted.le(.05).sum()))
    put("r1534/results.json",report)
    print(report)
def match():
    info={}
    for f,g,idcols,strict,values in [("main","independent",keys,exact,numbers),("tests","independent_tests",["model","ref","block"],["n"],["p"])]:
        def load(name):return pd.read_csv(f"r1534/{name}.csv").set_index(idcols).sort_index()
        a=load(f);b=load(g)
        assert a.index.is_unique and a.index.equals(b.index)
        assert a[strict].eq(b[strict]).all().all()
        gap=(a[values]-b[values]).abs().max()
        assert (gap<1e-8).all(),gap
        info[f]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1534/pairs.json",info)
if __name__=="__main__":run();match()
