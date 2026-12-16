"""ECB-BLS-FX 1.1. Compare quarterly and public release clocks with original controls."""
from turn422 import pd,np,out
from validate1497 import boot
from update import put
ids=["clock","delay","period"]
fields=["known","origin","end","mature","last","n_train"]
nums=["truth","U","hold","S","C","Sx","Cx"]
def run():
    a=pd.read_csv("r1506/paths.csv.gz").query("asset=='EURUSD' & measure=='vol' & h==5")
    out(a[ids+fields+nums],"r1511/main.csv")
    scores=pd.read_csv("r1507/metrics.csv").query("asset=='EURUSD' & measure=='vol' & h==5")
    records=[];results=[]
    for clock,d in a[a.delay==0].groupby("clock"):
        v=d.sort_values("origin");e=v[nums[1:]].sub(v.truth,axis=0).pow(2)
        wins=0
        for k in ["S","C"]:
            for ref in [k,"U","hold"]:
                gap=(e[ref]-e[k+"x"]).to_numpy()
                for l in [4,8]:
                    raw=boot(gap,l);adj=min(raw*792,1.)
                    records.append(dict(clock=clock,model=k+"x",ref=ref,block=l,n=len(v),p=raw,adjusted=adj))
                    wins+=int(adj<=.05)
        s=scores[scores.clock==clock].iloc[0]
        results.append(dict(clock=clock,n=len(v),C_gain=float(s.C_gain),simple=float(s.S_gain),passed=wins,initial=s.outcome))
    out(pd.DataFrame(records),"r1511/tests.csv")
    q=scores[scores.clock=="known"].iloc[0]
    assert q.n<60 and q.outcome=="BLOCKED"
    put("r1511/results.json",dict(paths=len(a),tests=len(records),n=int(q.n),skill=float(q.C_gain),status="BLOCKED",clocks=results))
    print(len(a),results)
def match():
    results={}
    for name,other,key,exact,values in [("main","independent",ids,fields,nums),("tests","independent_tests",
                ["clock","model","ref","block"],["n"],["p"])]:
        def read(f):return pd.read_csv("r1511/"+f+".csv").set_index(key).sort_index()
        x=read(name);y=read(other)
        assert x.index.is_unique and x.index.equals(y.index)
        assert x[exact].eq(y[exact]).all().all()
        gap=(x[values]-y[values]).abs().max()
        assert (gap<1e-8).all(),gap
        results[name]=dict(n=len(x),maximum=gap.to_dict())
    put("r1511/pairs.json",results)
if __name__=="__main__":run();match()
